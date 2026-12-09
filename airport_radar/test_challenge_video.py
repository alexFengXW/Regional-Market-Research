"""Tests for the challenge hand-off and the passenger-video signal gate."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import storage


class ChallengeHandOff(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.old_db = storage.DB
        storage.DB = Path(self.tmp.name) / 'test.sqlite3'
        storage.init()

    def tearDown(self):
        storage.DB = self.old_db
        self.tmp.cleanup()

    def test_challenge_is_visible_until_resolved(self):
        storage.record_challenges([
            {'resource_id': 7, 'url': 'https://example.org/tenders',
             'title': '招标门户', 'country': '阿曼', 'http': 403}])
        state = storage.state()
        self.assertEqual(state['challenges']['pending'], 1)
        self.assertEqual(state['challenges']['items'][0]['http_status'], 403)
        storage.resolve_challenges(['https://example.org/tenders'])
        self.assertEqual(storage.state()['challenges']['pending'], 0)

    def test_challenge_is_not_recorded_as_unchanged(self):
        before = storage.state()['today_changes']
        storage.record_challenges([
            {'resource_id': 9, 'url': 'https://example.net/x',
             'title': '受限源', 'country': '卡塔尔', 'http': 403}])
        self.assertEqual(storage.state()['today_changes'], before)


class VideoSignalGate(unittest.TestCase):
    def test_project_signal_required(self):
        import video_scan
        good = 'Dubai International Airport opens new CT X-ray screening lane for terminal 2'
        noise = 'Relaxing airport ASMR roleplay while travelling'
        explainer = 'How does airport security screening work? Explained in plain english'
        self.assertTrue(video_scan.has_project_signal(good))
        self.assertFalse(video_scan.has_project_signal(noise))
        self.assertFalse(video_scan.has_project_signal(explainer))

    def test_video_key_is_stable(self):
        import video_scan
        a = video_scan.video_key('https://www.youtube.com/watch?v=aMvQcKBY90A&t=30')
        b = video_scan.video_key('https://youtu.be/aMvQcKBY90A')
        self.assertEqual(a, b)
