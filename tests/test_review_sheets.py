"""校译单的查词稳定性、疑词送审、晚到撤签与开单性能。"""
import time

from runtime import storage
from tests.setup_case import Scenario

TRACKING = [
    'SURVEY-17', 'LINE-8', 'T-17-2', 'CTX-17', 'ALIGN-8', 'R-FR',
    'SURVEY-18', 'LINE-18', 'T-18-1', 'CTX-18', 'ALIGN-18', 'R-18',
    'SURVEY-19', 'LINE-19', 'T-19-1', 'CTX-19', 'ALIGN-19', 'R-19',
    'TRK-0021', 'TRK-0022', 'TRK-0023', 'TRK-0024', 'TRK-0025', 'TRK-0026',
    'TRK-0027', 'TRK-0028', 'TRK-0029', 'TRK-0030',
]
LONG_QUERY = 'wedge detail ' + ' '.join(TRACKING)


class ReviewSheetsTests(Scenario):
    def setUp(self):
        super().setUp()
        self.call('register-survey-context', {'code': 'CTX-18', 'building': '溪里资料棚', 'part': 'plinth', 'phase': 'recording', 'sheet': 'T-18-1', 'district': 'X-COUNTY', 'seen_day': 81})
        self.call('register-survey-context', {'code': 'CTX-19', 'building': '溪里资料棚', 'part': 'panel', 'phase': 'finishing', 'sheet': 'T-19-1', 'district': 'X-COUNTY', 'seen_day': 82})
        self.call('register-survey-line', {'code': 'LINE-18', 'context': 'CTX-18', 'locale': 'zh', 'transcription': '柱础楔样记录', 'paragraph': 3, 'source_ref': 'SURVEY-18', 'confirmed': 1, 'certainty': 0.9, 'context_seen': 1})
        self.call('register-survey-line', {'code': 'LINE-19', 'context': 'CTX-19', 'locale': 'zh', 'transcription': '板面楔样记录', 'paragraph': 5, 'source_ref': 'SURVEY-19', 'confirmed': 1, 'certainty': 0.9, 'context_seen': 1})
        self.call('register-term-sense', {'code': 'SENSE-17U', 'locale': 'en', 'phrase': 'wedge end detail', 'source_line': 'LINE-8', 'lexical_note': 'naming only this volume uses', 'canonical': 'WEDGE_END_NOTE', 'domain_weight': 0.5, 'source_seen': 1})
        self.call('register-term-sense', {'code': 'SENSE-17M', 'locale': 'en', 'phrase': 'wedge detail marker', 'source_line': 'LINE-8', 'lexical_note': 'naming shared across volumes', 'canonical': 'WEDGE_MARK', 'domain_weight': 0.4, 'source_seen': 1})
        self.call('register-term-sense', {'code': 'SENSE-18M', 'locale': 'en', 'phrase': 'wedge detail marker', 'source_line': 'LINE-18', 'lexical_note': 'naming shared across volumes', 'canonical': 'WEDGE_MARK', 'domain_weight': 0.4, 'source_seen': 1})
        self.call('register-term-sense', {'code': 'SENSE-19M', 'locale': 'en', 'phrase': 'wedge detail marker', 'source_line': 'LINE-19', 'lexical_note': 'naming shared across volumes', 'canonical': 'WEDGE_MARK', 'domain_weight': 0.4, 'source_seen': 1})
        self.call('register-term-sense', {'code': 'SENSE-18A', 'locale': 'en', 'phrase': 'plinth band', 'source_line': 'LINE-18', 'lexical_note': 'plinth note', 'canonical': 'PLINTH_BAND', 'domain_weight': 0.8, 'source_seen': 1})
        self.call('register-term-sense', {'code': 'SENSE-18B', 'locale': 'fr', 'phrase': 'bande de socle', 'source_line': 'LINE-18', 'lexical_note': 'note de socle', 'canonical': 'PLINTH_BAND', 'domain_weight': 0.8, 'source_seen': 1})
        self.call('register-term-sense', {'code': 'SENSE-19A', 'locale': 'en', 'phrase': 'panel seam', 'source_line': 'LINE-19', 'lexical_note': 'panel note', 'canonical': 'PANEL_SEAM', 'domain_weight': 0.8, 'source_seen': 1})
        self.call('register-term-sense', {'code': 'SENSE-19B', 'locale': 'fr', 'phrase': 'joint de panneau', 'source_line': 'LINE-19', 'lexical_note': 'note de panneau', 'canonical': 'PANEL_SEAM', 'domain_weight': 0.8, 'source_seen': 1})
        self.call('register-rendering-decision', {'code': 'ALIGN-18', 'origin': 'SENSE-18A', 'destination': 'SENSE-18B', 'judgement': 'equivalent', 'origin_seen': 1, 'destination_seen': 1, 'reviewer': '木构调查编辑台', 'witness': '勘录 T-18-1 / 第 3 行'})
        self.call('register-rendering-decision', {'code': 'ALIGN-19', 'origin': 'SENSE-19A', 'destination': 'SENSE-19B', 'judgement': 'equivalent', 'origin_seen': 1, 'destination_seen': 1, 'reviewer': '木构调查编辑台', 'witness': '勘录 T-19-1 / 第 5 行'})
        self.call('register-citation-request', {'code': 'R-18', 'context': 'CTX-18', 'term': 'plinth band', 'source_locale': 'en', 'target_locale': 'fr', 'decision': 'ALIGN-18', 'decision_seen': 1, 'publication': '建筑调查第 1 册'})
        self.call('register-citation-request', {'code': 'R-19', 'context': 'CTX-19', 'term': 'panel seam', 'source_locale': 'en', 'target_locale': 'fr', 'decision': 'ALIGN-19', 'decision_seen': 1, 'publication': '建筑调查第 3 册'})

    def open_sheet(self, code, **overrides):
        body = {'code': code, 'context': 'CTX-17', 'query': 'wedge detail'}
        body.update(overrides)
        return self.call('open-review-sheet', body)

    def test_tracking_numbers_find_documents_but_never_move_terms(self):
        short = self.open_sheet('RS-01')
        long = self.open_sheet('RS-02', query=LONG_QUERY, tracking=TRACKING)
        self.assertEqual([row['sense'] for row in short['citable']], ['SENSE-8', 'SENSE-8F'])
        self.assertEqual(short['citable'], long['citable'])
        self.assertEqual(short['submission'], long['submission'])
        self.assertEqual(short['deferred'], long['deferred'])
        self.assertEqual(short['tracking'], [])
        self.assertEqual(long['tracking'], TRACKING)
        found = {item['tracking']: item['found'] for item in long['documents']}
        self.assertEqual(found['SURVEY-17'], [{'kind': 'line', 'code': 'LINE-8'}])
        self.assertEqual(found['LINE-8'], [{'kind': 'line', 'code': 'LINE-8'}])
        self.assertEqual(found['T-17-2'], [{'kind': 'context', 'code': 'CTX-17'}])
        self.assertEqual(found['CTX-17'], [{'kind': 'context', 'code': 'CTX-17'}])
        self.assertEqual(found['ALIGN-8'], [{'kind': 'decision', 'code': 'ALIGN-8'}])
        self.assertEqual(found['R-FR'], [{'kind': 'citation', 'code': 'R-FR'}])
        self.assertEqual(found['TRK-0021'], [])

    def test_citable_terms_carry_verified_source_and_sign_off(self):
        sheet = self.open_sheet('RS-11')
        first, second = sheet['citable']
        self.assertEqual(first['sense'], 'SENSE-8')
        self.assertEqual(first['source'], {'line': 'LINE-8', 'context': 'CTX-17', 'transcription': '梁端楔部留样记录',
                                           'paragraph': 8, 'source_ref': 'SURVEY-17', 'line_revision': 1})
        self.assertEqual(first['sign_off'], {'decision': 'ALIGN-8', 'decision_revision': 1,
                                             'rendering': 'détail de cale', 'witness': '勘录 T-17-2 / 第 8 行'})
        self.assertEqual(second['sense'], 'SENSE-8F')
        self.assertEqual(second['source']['transcription'], '梁端楔部留样记录')
        self.assertEqual(second['sign_off']['decision'], 'ALIGN-8')
        self.assertEqual(second['sign_off']['rendering'], 'wedge detail')

    def test_one_doubtful_term_submitted_with_its_volumes(self):
        sheet = self.open_sheet('RS-12')
        submission = sheet['submission']
        self.assertEqual(submission['sense'], 'SENSE-17U')
        self.assertEqual(submission['phrase'], 'wedge end detail')
        self.assertEqual(submission['contexts'], ['CTX-17'])
        self.assertEqual(submission['volumes'], ['建筑调查第 2 册'])
        self.assertEqual(submission['source']['line'], 'LINE-8')
        self.assertEqual([item['sense'] for item in sheet['deferred']], ['SENSE-17M'])
        self.assertEqual(sheet['deferred'][0]['contexts'], ['CTX-17', 'CTX-18', 'CTX-19'])
        self.assertEqual(sheet['deferred'][0]['volumes'], ['建筑调查第 1 册', '建筑调查第 2 册', '建筑调查第 3 册'])

    def test_doubtful_terms_are_never_citable(self):
        sheet = self.open_sheet('RS-13')
        citable = [row['sense'] for row in sheet['citable']]
        self.assertEqual(citable, ['SENSE-8', 'SENSE-8F'])
        self.assertNotIn(sheet['submission']['sense'], citable)
        self.assertNotIn('SENSE-17U', citable)
        self.assertNotIn('SENSE-17M', citable)

    def test_replay_with_same_number_returns_the_opened_sheet(self):
        opened = self.open_sheet('RS-14')
        replayed = self.open_sheet('RS-14')
        self.assertEqual(replayed, opened)
        self.assertEqual(len(self.call('browse-review-sheets')['items']), 1)
        via_get = self.call('get-review-sheet', {'code': 'RS-14'}, 'viewer')
        self.assertEqual(via_get, opened)

    def test_same_number_with_a_different_request_conflicts(self):
        self.open_sheet('RS-15')
        self.rejected('open-review-sheet', {'code': 'RS-15', 'context': 'CTX-17', 'query': 'cale'}, 'sheet_conflict')
        self.assertEqual(self.call('get-review-sheet', {'code': 'RS-15'})['query'], 'wedge detail')

    def test_late_revocation_only_changes_new_sheets(self):
        opened = self.open_sheet('RS-16')
        self.call('withdraw-rendering-decision', {'code': 'ALIGN-8', 'if_revision': 1})
        fresh = self.open_sheet('RS-17')
        self.assertEqual(fresh['citable'], [])
        self.assertEqual(fresh['status'], 'review_only')
        self.assertEqual(fresh['submission']['sense'], 'SENSE-8')
        self.assertEqual(fresh['submission']['volumes'], ['建筑调查第 2 册'])
        replayed = self.open_sheet('RS-16')
        self.assertEqual(replayed, opened)
        self.assertEqual([row['sense'] for row in replayed['citable']], ['SENSE-8', 'SENSE-8F'])
        self.assertEqual(replayed['citable'][0]['sign_off']['decision'], 'ALIGN-8')
        self.assertEqual(replayed['submission']['sense'], 'SENSE-17U')

    def test_no_doubtful_term_leaves_the_submission_empty(self):
        sheet = self.open_sheet('RS-18', query='cale')
        self.assertEqual(sheet['status'], 'ready')
        self.assertEqual([row['sense'] for row in sheet['citable']], ['SENSE-8F'])
        self.assertIsNone(sheet['submission'])
        self.assertEqual(sheet['deferred'], [])

    def test_query_made_only_of_tracking_numbers_is_empty(self):
        sheet = self.open_sheet('RS-19', query=' '.join(TRACKING), tracking=TRACKING)
        self.assertEqual(sheet['status'], 'empty_query')
        self.assertEqual(sheet['citable'], [])
        self.assertIsNone(sheet['submission'])

    def test_archive_context_opens_an_empty_sheet(self):
        self.call('withdraw-survey-context', {'code': 'CTX-17', 'if_revision': 1})
        sheet = self.open_sheet('RS-20')
        self.assertEqual(sheet['status'], 'archive_context')
        self.assertEqual(sheet['citable'], [])
        self.assertIsNone(sheet['submission'])

    def test_permissions(self):
        self.rejected('open-review-sheet', {'code': 'RS-21', 'context': 'CTX-17', 'query': 'wedge detail'}, 'forbidden', 'viewer')
        sheet = self.call('open-review-sheet', {'code': 'RS-21', 'context': 'CTX-17', 'query': 'wedge detail'}, 'operator')
        self.assertEqual(sheet['opened_by'], 'operator')
        self.assertEqual(self.call('get-review-sheet', {'code': 'RS-21'}, 'viewer')['sheet'], 'RS-21')
        self.assertEqual(len(self.call('browse-review-sheets', {}, 'viewer')['items']), 1)

    def test_dirty_inputs_rejected(self):
        self.rejected('open-review-sheet', {'code': 'RS-22', 'context': 'CTX-17', 'query': 'wedge detail', 'tracking': 'SURVEY-17'}, 'invalid_field')
        self.rejected('open-review-sheet', {'code': 'RS-22', 'context': 'CTX-17', 'query': 'wedge detail', 'tracking': ['TRK-%04d' % i for i in range(31)]}, 'invalid_field')
        self.rejected('open-review-sheet', {'code': 'RS-22', 'context': 'CTX-17', 'query': 'wedge detail', 'tracking': ['bad code']}, 'invalid_field')
        self.rejected('open-review-sheet', {'code': 'RS-22', 'context': 'CTX-17', 'query': 'wedge detail', 'star_meter': 1}, 'unknown_fields')
        self.rejected('open-review-sheet', {'code': 'RS-22', 'context': 'CTX-99', 'query': 'wedge detail'}, 'unknown_reference')
        self.rejected('get-review-sheet', {'code': 'RS-99'}, 'unknown_reference')
        self.assertEqual(self.call('browse-review-sheets')['items'], [])

    def test_browse_paginates_and_filters(self):
        for i in range(3):
            self.open_sheet('RS-3%d' % i)
        page = self.call('browse-review-sheets', {'limit': 2})
        self.assertEqual([row['code'] for row in page['items']], ['RS-30', 'RS-31'])
        self.assertEqual(page['next'], 'RS-31')
        rest = self.call('browse-review-sheets', {'limit': 2, 'after': page['next']})
        self.assertEqual([row['code'] for row in rest['items']], ['RS-32'])
        self.assertIsNone(rest['next'])
        self.assertEqual(len(self.call('browse-review-sheets', {'status': 'ready'})['items']), 3)
        self.assertEqual(len(self.call('browse-review-sheets', {'context': 'CTX-17'})['items']), 3)
        self.rejected('browse-review-sheets', {'star_meter': 1}, 'unknown_fields')

    def test_performance_with_384_senses_and_40_sheets(self):
        with storage.transaction(self.path) as conn:
            for i in range(372):
                conn.execute("INSERT INTO term_senses(code, locale, phrase, source_line, lexical_note, canonical, domain_weight, source_seen) VALUES (?, 'en', ?, 'LINE-8', 'bulk filler', 'BULK_FILL', 0.1, 1)",
                             ('SENSE-BULK-%04d' % i, 'bulk filler phrase %04d' % i))
            total = conn.execute('SELECT count(*) FROM term_senses').fetchone()[0]
        self.assertEqual(total, 384)
        self.open_sheet('RS-WARM')
        timings = []
        sheets = []
        for i in range(40):
            body = {'code': 'RS-PERF-%02d' % i, 'context': 'CTX-17'}
            if i % 2:
                body['query'] = LONG_QUERY
                body['tracking'] = TRACKING
            else:
                body['query'] = 'wedge detail'
            start = time.perf_counter()
            sheets.append(self.call('open-review-sheet', body))
            timings.append((time.perf_counter() - start) * 1000)
        within = sum(ms <= 12 for ms in timings)
        self.assertGreaterEqual(within, 38, 'sheet timings ms: %s' % [round(ms, 2) for ms in timings])
        for sheet in sheets:
            self.assertEqual(sheet['status'], 'ready')
            self.assertEqual([row['sense'] for row in sheet['citable']], ['SENSE-8', 'SENSE-8F'])
            self.assertEqual(sheet['submission']['sense'], 'SENSE-17U')
            self.assertEqual(sheet['citable'], sheets[0]['citable'])
