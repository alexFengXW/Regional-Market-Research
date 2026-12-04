"""Focused tests for the daily highlight and duplicate-import rules."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import storage

class ImportRules(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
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
        self.assertEqual(storage.state()['today_changes'],initial+2)

    def test_unrelated_runway_and_road_leads_are_archived(self):
        visible={r['id']:r for r in storage.state()['resources']}
        archived={r['id']:r for r in storage.state(include_archived=True)['resources']}
        self.assertTrue({85,152}.isdisjoint(visible))
        self.assertEqual(archived[85]['bhs_scope'],'excluded')
        self.assertEqual(archived[152]['bhs_scope'],'excluded')
        self.assertEqual(visible[84]['bhs_scope'],'explicit')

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

if __name__=='__main__':unittest.main()
