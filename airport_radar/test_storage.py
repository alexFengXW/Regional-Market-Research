"""Focused tests for the daily highlight and duplicate-import rules."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import storage

class ImportRules(unittest.TestCase):
    def setUp(self):
        # Windows may still hold the SQLite WAL handle briefly; cleanup errors are harmless.
        self.tmp=tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.old_db=storage.DB
        storage.DB=Path(self.tmp.name)/'test.sqlite3'
        storage.init()

    def tearDown(self):
        storage.DB=self.old_db
        self.tmp.cleanup()

    def test_unchanged_and_blocked_never_create_highlight(self):
        initial=storage.state()['today_changes']
        storage.import_batch({'checks':[
            {'resource_id':12,'outcome':'unchanged','summary':'2024年年度数据仍为最近核实的参考期。今日查看该官方页面，未发现新的年度报告。'},
            {'resource_id':1,'outcome':'blocked'}]})
        state=storage.state()
        self.assertEqual(state['today_changes'],initial)
        self.assertEqual(state['resources'][0]['summary_status'],'blocked')

    def test_material_change_and_new_source_are_idempotent(self):
        initial=storage.state()['today_changes']
        check={'resource_id':12,'outcome':'changed','headline':'测试用报告',
               'summary':'这只是自动测试文本。不会进入交付数据库。',
               'evidence_url':'https://www.cas.gov.lb/national-accounts/',
               'source_published_at':'2026-12-04','event_key':'unique-test-report'}
        new={'country':'约旦','category':'项目','title':'测试来源','url':'https://example.gov.jo/test',
             'purpose':'验证去重','access':'公开','frequency':'每日','priority':'A',
             'summary':'这是测试来源。不会进入交付数据库。'}
        with patch.object(storage,'now',return_value=storage.today()+'T09:00:00+08:00'):
            a=storage.import_batch({'checks':[check],'new_resources':[new]})
            b=storage.import_batch({'checks':[check],'new_resources':[new]})
        self.assertEqual((a['changed'],a['discovered']),(1,1))
        self.assertEqual((b['changed'],b['discovered'],b['duplicates']),(0,0,2))
        # 新增监测来源只补充入口，不计入实质进展；只有 material 变化计数。
        self.assertEqual(storage.state()['today_changes'],initial+1)

    def test_unrelated_runway_and_road_leads_are_archived(self):
        visible={r['id']:r for r in storage.state()['resources']}
        archived={r['id']:r for r in storage.state(include_archived=True)['resources']}
        self.assertTrue({85,152}.isdisjoint(visible))
        self.assertEqual(archived[85]['bhs_scope'],'excluded')
        self.assertEqual(archived[152]['bhs_scope'],'excluded')
        self.assertEqual(visible[84]['bhs_scope'],'explicit')
        self.assertEqual((visible[84]['section'],visible[84]['stage']),('tender','closed'))
        self.assertEqual((visible[17]['section'],visible[17]['stage']),('lead','tracking'))
        self.assertEqual(visible[12]['section'],'economy')

    def test_explicit_bhs_requires_a_component_and_evidence(self):
        new={'country':'阿曼','category':'项目','title':'测试BHS项目',
             'url':'https://example.gov.om/bhs','purpose':'验证范围',
             'access':'公开','frequency':'每日','priority':'A',
             'summary':'测试用摘要。此链接不是交付数据。','bhs_scope':'explicit'}
        with self.assertRaisesRegex(ValueError,'部件'):
            storage.add_resource(new)
        new['bhs_components']=['行李输送']
        with self.assertRaisesRegex(ValueError,'证据'):
            storage.add_resource(new)
        new['evidence_url']=new['url']
        rid=storage.add_resource(new)
        created=next(r for r in storage.state()['resources'] if r['id']==rid)
        self.assertEqual(created['bhs_scope'],'explicit')
        self.assertEqual((created['section'],created['stage']),('lead','unknown'))

    def test_new_procurement_portal_is_not_an_explicit_tender(self):
        portal={'country':'卡塔尔','category':'招标','title':'测试采购入口',
                'url':'https://example.qa/tenders','purpose':'仅作入口',
                'access':'公开','frequency':'每日','priority':'B',
                'summary':'测试采购入口。没有已核实的BHS公告。'}
        rid=storage.add_resource(portal)
        created=next(r for r in storage.state()['resources'] if r['id']==rid)
        self.assertEqual((created['section'],created['stage'],created['bhs_scope']),
                         ('tender','portal','monitor'))

    def test_normalized_urls_deduplicate_without_merging_project_ids(self):
        new={'country':'阿曼','category':'招标','title':'测试采购入口',
             'url':'https://www.example.gov.om/tenders/?id=42&lang=en',
             'purpose':'验证网址去重','access':'公开','frequency':'每日','priority':'B',
             'summary':'测试入口。不是交付数据。'}
        storage.add_resource(new)
        duplicate={**new,'url':'https://example.gov.om/tenders?lang=en&utm_source=daily&id=42#notice'}
        with self.assertRaisesRegex(ValueError,'已存在'):
            storage.add_resource(duplicate)
        count=storage.import_batch({'new_resources':[duplicate]})
        self.assertEqual(count['duplicates'],1)
        distinct={**new,'url':'https://example.gov.om/tenders?id=43&lang=en'}
        storage.add_resource(distinct)
        self.assertEqual(storage.canonical_url(new['url']).split('?',1)[1],'id=42&lang=en')

    def test_curated_candidate_preserves_resources_and_open_requires_official_proof(self):
        before=storage.state()
        item={'kind':'tender_notice','item_key':'test-airport-2026','country':'阿曼',
              'track':'passenger','subtype':'安检机采购','title':'测试聚合线索',
              'status':'candidate','source_url':'https://example.org/notice/42',
              'published_at':'2026-11-01','observed_at':'2026-12-07',
              'details':{'deadline':'2026-11-30','note':'原站尚未核实'}}
        self.assertEqual(storage.import_curated({'items':[item]})['updated'],1)
        self.assertEqual(storage.import_curated({'items':[item]})['updated'],0)
        after=storage.state()
        self.assertEqual(len(after['curated']),1)
        self.assertEqual(len(after['resources']),len(before['resources']))
        self.assertEqual(after['today_changes'],before['today_changes'])
        with self.assertRaisesRegex(ValueError,'官方公告'):
            storage.import_curated({'items':[{**item,'status':'open'}]})

class FirstSeenRules(unittest.TestCase):
    """今日更新 = 首次发现日是今天；老条目重导入不得回到首页。"""

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.old_db=storage.DB
        storage.DB=Path(self.tmp.name)/'test.sqlite3'
        storage.init()

    def tearDown(self):
        storage.DB=self.old_db
        self.tmp.cleanup()

    def _news(self, key, first_seen=None, title='阿曼机场安检通道改造'):
        item={'kind':'country_news','item_key':key,'country':'阿曼','track':'general',
              'subtype':'国别要闻','title':title,'status':'background',
              'source_url':'https://example.com/'+key,'published_at':storage.today(),
              'details':{'note':'旅检通道升级','cross_border':False}}
        if first_seen:
            item['first_seen']=first_seen
        return item

    def test_reimport_keeps_first_seen(self):
        storage.import_curated({'items':[self._news('k1','2026-01-05')]})
        storage.import_curated({'items':[self._news('k1','2026-01-05', title='改过标题也不许重排')]})
        with storage.db() as con:
            row=con.execute("SELECT first_seen,title FROM curated_items WHERE item_key='k1'").fetchone()
        self.assertEqual(row['first_seen'],'2026-01-05')
        self.assertEqual(row['title'],'改过标题也不许重排')

    def test_old_items_leave_today_and_enter_archive(self):
        storage.import_curated({'items':[self._news('old','2026-01-05'),
                                         self._news('new',storage.today())]})
        with storage.db() as con:
            today=[x['key'] for x in storage.today_feed(con,'economy')]
            archived=[x['key'] for day in storage.archive_feed(con,'economy',400) for x in day['items']]
        self.assertIn('new',today)
        self.assertNotIn('old',today)
        self.assertIn('old',archived)


if __name__=='__main__':
    unittest.main()
