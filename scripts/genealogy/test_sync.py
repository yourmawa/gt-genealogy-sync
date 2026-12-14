import json
import unittest
from unittest.mock import patch
from build import APP, ROOT, REPOS, build, parts

STAMP = '2026-01-01T00:00:00+00:00'
CSV = ('Model,Organization,Publication date,Domain,Base model\n'
       'Qwen3-4B,Alibaba,2025,Language,Parent\n'
       'DeepSeek-R1-Distill-Qwen-7B,DeepSeek,2025,Language,\n')

def card(repo):
    return {'repo':repo,'base_models':['owner/parent'],'source':'https://huggingface.co/'+repo}

class SyncTest(unittest.TestCase):
    def setUp(self):
        self.script = 'before\nimportCatalog('+json.dumps({'models':[],'attribution':'Epoch AI'})+');after'

    def test_merge_and_repeat(self):
        first,_ = build(self.script,CSV,card,STAMP)
        next_csv = CSV.replace('2025','2026')+'Qwen3-4B,Alibaba,2026,Language,Parent\n'
        second,entry = build(first,next_csv,card,STAMP)
        self.assertEqual(len(entry['updated']),2)
        self.assertFalse(entry['added'])
        self.assertEqual(entry['total'],2)
        third,entry = build(second,next_csv,card,STAMP)
        self.assertEqual(second,third)
        self.assertFalse(entry['updated'])
        self.assertEqual(parts(first)[0::2],parts(second)[0::2])

    def test_failure_does_not_write(self):
        from build import main
        targets=[ROOT/APP,ROOT/'genealogy/sync-log.json',ROOT/'client'/APP]
        def snapshot():
            return [p.read_bytes() if p.exists() else None for p in targets]
        original=snapshot()
        with patch('build.fetch',return_value='Model,Organization,Publication date\n'),self.assertRaises(ValueError):
            main()
        self.assertEqual(original,snapshot())
        with self.assertRaises(TimeoutError):
            build(self.script,CSV,lambda _: (_ for _ in ()).throw(TimeoutError()),STAMP)

if __name__ == '__main__':
    unittest.main()
