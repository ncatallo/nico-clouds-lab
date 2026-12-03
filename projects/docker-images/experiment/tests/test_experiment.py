import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
import experiment


class EvidenceTests(unittest.TestCase):
    def test_module_cache_uses_the_matching_step(self):
        self.assertTrue(experiment.module_step_cached('#8 [build 4/6] RUN go mod download\n#8 CACHED\n'))
        self.assertFalse(experiment.module_step_cached('#8 [build 4/6] RUN go mod download\n#8 DONE 0.3s\n#9 CACHED\n'))

    def test_token_hidden_in_an_old_layer_is_detected(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'image.tar'
            layer = io.BytesIO()
            with tarfile.open(fileobj=layer, mode='w') as t:
                m = tarfile.TarInfo('fake-token.txt')
                m.size = len(experiment.TOKEN)
                t.addfile(m, io.BytesIO(experiment.TOKEN))
            with tarfile.open(path, 'w') as t:
                for name, data in [('manifest.json', json.dumps([{'Layers': ['layer.tar']}]).encode()),
                                   ('layer.tar', layer.getvalue())]:
                    m = tarfile.TarInfo(name)
                    m.size = len(data)
                    t.addfile(m, io.BytesIO(data))
            self.assertEqual(experiment.token_layers(path)[0]['path'], 'fake-token.txt')

    def test_summary_does_not_pick_the_fastest_run(self):
        self.assertEqual(experiment.summarize([9., 1., 2.]),
                         {'n': 3, 'median': 2., 'minimum': 1., 'maximum': 9.})
