"""查词时开校译单：跟单号只用于找单据，可引用的词附核读原文与有效双语签认，每单送审一个疑词。"""
import json
from datetime import datetime, timezone
from hashlib import sha256

from runtime.errors import BusinessError
from runtime.records import expect, pick, read, require, rows, terms

TABLE = 'review_sheets'
OPEN_FIELDS = ('code', 'context', 'query', 'tracking', 'locale')
MIN_CONFIDENCE = 0.8
MAX_TRACKING = 30


def digest_of(body):
    payload = json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    return sha256(payload.encode()).hexdigest()


def tracking_codes(body):
    value = body.get('tracking', [])
    if not isinstance(value, list) or len(value) > MAX_TRACKING:
        raise BusinessError('tracking does not match list:0:30', 400, code='invalid_field')
    codes = [read({'tracking': item}, 'tracking', 'code') for item in value]
    return list(dict.fromkeys(codes))


def load_state(conn):
    contexts = {row['code']: row for row in rows(conn, 'SELECT * FROM survey_contexts')}
    lines = {row['code']: row for row in rows(conn, 'SELECT * FROM source_lines')}
    senses = {row['code']: row for row in rows(conn, 'SELECT * FROM term_senses')}
    decisions = rows(conn, 'SELECT * FROM translation_decisions')
    citations = rows(conn, 'SELECT * FROM citation_requests')
    return contexts, lines, senses, decisions, citations


def line_eligible(line, context):
    """Mirror check-survey-line: confirmed, current and clear enough to cite."""
    return (not line['withdrawn'] and not context['withdrawn'] and line['confirmed']
            and line['context_seen'] == context['revision'] and line['certainty'] >= MIN_CONFIDENCE)


def decision_equivalent(decision, senses, lines, contexts):
    """Mirror check-rendering-decision: a live, current, equivalent bilingual sign-off."""
    if decision['withdrawn']:
        return False
    pair = [senses.get(decision['origin']), senses.get(decision['destination'])]
    if any(word is None or word['withdrawn'] for word in pair):
        return False
    sources = [lines[word['source_line']] for word in pair]
    rooms = [contexts[line['context']] for line in sources]
    if not all(line_eligible(line, room) for line, room in zip(sources, rooms)):
        return False
    if any(word['source_seen'] != line['revision'] for word, line in zip(pair, sources)):
        return False
    left, right = pair
    if (left['revision'], right['revision']) != (decision['origin_seen'], decision['destination_seen']):
        return False
    if (rooms[0]['part'], rooms[0]['phase']) != (rooms[1]['part'], rooms[1]['phase']):
        return False
    return decision['judgement'] == 'equivalent' and left['canonical'] == right['canonical']


def score_of(query_tokens, sense, locale):
    tokens = terms(sense['phrase'])
    overlap = len(query_tokens & tokens)
    if not overlap:
        return None
    score = 2 * overlap / max(len(query_tokens), len(tokens)) + sense['domain_weight']
    if locale is not None and locale == sense['locale']:
        score += 0.25
    return round(score, 6)


def pool(context, query_tokens, locale, senses, lines, contexts):
    """Senses of the same part and phase with a verified source, ranked like search-repair-senses."""
    found = []
    for sense in senses.values():
        if sense['withdrawn']:
            continue
        line = lines[sense['source_line']]
        room = contexts[line['context']]
        if (context['part'], context['phase']) != (room['part'], room['phase']):
            continue
        if not line_eligible(line, room) or sense['source_seen'] != line['revision']:
            continue
        score = score_of(query_tokens, sense, locale)
        if score is not None:
            found.append((sense, line, room, score))
    found.sort(key=lambda item: (-item[3], item[0]['code']))
    return found


def sign_offs(senses, lines, contexts, decisions):
    granted = {}
    for decision in sorted(decisions, key=lambda row: row['code']):
        if not decision_equivalent(decision, senses, lines, contexts):
            continue
        for side in ('origin', 'destination'):
            granted.setdefault(decision[side], []).append(decision)
    return granted


def sharing(canonical, senses, lines, citations):
    """Contexts where the naming appears and the report volumes those contexts belong to."""
    rooms = sorted({lines[sense['source_line']]['context'] for sense in senses.values()
                    if not sense['withdrawn'] and sense['canonical'] == canonical})
    volumes = sorted({citation['publication'] for citation in citations
                      if not citation['withdrawn'] and citation['context'] in rooms})
    return rooms, volumes


def documents(tracking, contexts, lines, decisions, citations):
    """Tracking numbers only locate records; they never touch the term ranking."""
    found = []
    for code in tracking:
        hits = []
        for room in contexts.values():
            if code in (room['code'], room['sheet']):
                hits.append({'kind': 'context', 'code': room['code']})
        for line in lines.values():
            if code in (line['code'], line['source_ref']):
                hits.append({'kind': 'line', 'code': line['code']})
        for decision in decisions:
            if code == decision['code']:
                hits.append({'kind': 'decision', 'code': decision['code']})
        for citation in citations:
            if code == citation['code']:
                hits.append({'kind': 'citation', 'code': citation['code']})
        hits.sort(key=lambda hit: (hit['kind'], hit['code']))
        found.append({'tracking': code, 'found': hits})
    return found


def source_of(line, room):
    return {'line': line['code'], 'context': room['code'], 'transcription': line['transcription'],
            'paragraph': line['paragraph'], 'source_ref': line['source_ref'], 'line_revision': line['revision']}


def open_sheet(conn, body, role):
    expect(body, OPEN_FIELDS)
    code = read(body, 'code', 'code')
    query = read(body, 'query', 'text')
    locale = read(body, 'locale', 'choice:zh:en:fr') if 'locale' in body else None
    tracking = tracking_codes(body)
    context = require(conn, 'survey_contexts', read(body, 'context', 'code'))
    digest = digest_of(body)
    existing = pick(conn, TABLE, code)
    if existing is not None:
        if existing['request_digest'] != digest:
            raise BusinessError('Sheet number was used with a different request', 409, code='sheet_conflict')
        return json.loads(existing['sheet'])

    contexts, lines, senses, decisions, citations = load_state(conn)
    noise = set()
    for item in tracking:
        noise |= terms(item)
    query_tokens = terms(query) - noise
    sheet = {
        'sheet': code,
        'context': context['code'],
        'part': context['part'],
        'phase': context['phase'],
        'query': query,
        'locale': locale,
        'tracking': tracking,
        'documents': documents(tracking, contexts, lines, decisions, citations),
        'citable': [],
        'submission': None,
        'deferred': [],
        'opened_by': role,
        'opened_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
    }
    if context['withdrawn']:
        sheet['status'] = 'archive_context'
    elif not query_tokens:
        sheet['status'] = 'empty_query'
    else:
        granted = sign_offs(senses, lines, contexts, decisions)
        doubtful = []
        for sense, line, room, score in pool(context, query_tokens, locale, senses, lines, contexts):
            entry = {'sense': sense['code'], 'phrase': sense['phrase'], 'locale': sense['locale'],
                     'canonical': sense['canonical'], 'score': score, 'source': source_of(line, room)}
            decisions_for_sense = granted.get(sense['code'])
            if decisions_for_sense:
                decision = decisions_for_sense[0]
                other_code = decision['destination'] if decision['origin'] == sense['code'] else decision['origin']
                entry['sign_off'] = {'decision': decision['code'], 'decision_revision': decision['revision'],
                                     'rendering': senses[other_code]['phrase'], 'witness': decision['witness']}
                sheet['citable'].append(entry)
            else:
                rooms, volumes = sharing(sense['canonical'], senses, lines, citations)
                entry['contexts'] = rooms
                entry['volumes'] = volumes
                doubtful.append((len(rooms), -score, sense['code'], entry))
        # 每张单只送审一个疑词：本册独有的叫法只有本册的单能送，优先；共用的叫法任何一册都能送。
        doubtful.sort(key=lambda item: (item[0], item[1], item[2]))
        if doubtful:
            sheet['submission'] = doubtful[0][3]
            sheet['deferred'] = [item[3] for item in doubtful[1:]]
        if sheet['citable']:
            sheet['status'] = 'ready'
        elif sheet['submission'] is not None:
            sheet['status'] = 'review_only'
        else:
            sheet['status'] = 'empty'
    stored = json.dumps(sheet, ensure_ascii=False, sort_keys=True)
    conn.execute(
        'INSERT INTO review_sheets(code, context, actor_role, status, request_digest, sheet) VALUES (?, ?, ?, ?, ?, ?)',
        (code, context['code'], role, sheet['status'], digest, stored))
    return sheet


def current(conn, body, role):
    """Return the sheet exactly as it was opened, even if evidence was later revoked."""
    code = read(body, 'code', 'code')
    row = pick(conn, TABLE, code)
    if row is None:
        raise BusinessError(f'Unknown {TABLE} reference {code}', 404, code='unknown_reference')
    return json.loads(row['sheet'])


def browse(conn, body, role):
    limit = read(body, 'limit', 'int:1:100', default=30)
    cursor = read(body, 'after', 'code', default=None)
    expect(body, ('limit', 'after', 'context', 'status'))
    where = ['1=1']
    values = []
    if cursor is not None:
        where.append('code > ?')
        values.append(cursor)
    for column, policy in (('context', 'code'), ('status', 'text')):
        if column in body:
            where.append(column + '=?')
            values.append(read(body, column, policy))
    where_sql = ' AND '.join(where)
    matches = rows(conn, f'SELECT code, context, status, actor_role, created_at FROM {TABLE} WHERE {where_sql} ORDER BY code LIMIT ?', (*values, limit + 1))
    return {'items': matches[:limit], 'next': matches[limit-1]['code'] if len(matches) > limit else None}
