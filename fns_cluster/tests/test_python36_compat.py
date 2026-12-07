"""Check Python 3.6 syntax and the older APIs used by cluster entry points.
These checks run on the host interpreter; they are not a real Python 3.6 run.
"""
import ast
import contextlib
import io
import json
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT=Path(__file__).resolve().parents[1]
STUDY=ROOT/'keff/parameter_study'
sys.path.insert(0,str(STUDY/'scripts'))
import submit
import collect


class Python36CompatibilityTests(unittest.TestCase):
    def test_cluster_sources_use_python36_syntax(self):
        for path in ROOT.rglob('*.py'):
            if sys.version_info >= (3,8):
                ast.parse(path.read_text(),filename=str(path),feature_version=6)
            else:
                ast.parse(path.read_text(),filename=str(path))

    def test_array_and_collection_submit_with_older_subprocess_api(self):
        calls=[]
        # Python 3.6 does not accept text= or capture_output=.
        def legacy_run(command,stdout=None,stderr=None,universal_newlines=False):
            self.assertEqual(stdout,subprocess.PIPE)
            self.assertEqual(stderr,subprocess.PIPE)
            self.assertTrue(universal_newlines)
            calls.append(command)
            return subprocess.CompletedProcess(command,0,str(1000+len(calls))+'\n','')
        with tempfile.TemporaryDirectory(prefix='fns compatibility ') as td:
            study=Path(td)
            (study/'manifest.json').write_text((STUDY/'manifest.json').read_text())
            args=['submit.py','--study',str(study),'--resources',str(STUDY/'slurm/resources.json'),
                  '--pilot','--collect-after','--submit']
            with mock.patch.object(sys,'argv',args),mock.patch.object(submit.subprocess,'run',side_effect=legacy_run),mock.patch.object(shlex,'join',side_effect=AttributeError('Python 3.6 has no join'),create=True),contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(SystemExit) as stop: submit.main()
            self.assertEqual(stop.exception.code,0)
        self.assertEqual(len(calls),2)
        self.assertIn('--ntasks=112',calls[0])
        self.assertIn('--dependency=afterany:1001',calls[1])
        command=['path with spaces',"O'Brien",'$(do-not-execute)','']
        self.assertEqual(shlex.split(submit.shell_join(command)),command)

    def test_collection_cleanup_with_older_pathlib_api(self):
        original_unlink=Path.unlink
        # Python 3.6 has no missing_ok parameter.
        def legacy_unlink(path):
            return original_unlink(path)
        with tempfile.TemporaryDirectory() as td:
            output=Path(td)/'report'
            args=['collect.py','--study',str(STUDY),'--attempt','synthetic_missing_36',
                  '--output',str(output),'--no-plots']
            with mock.patch.object(sys,'argv',args),mock.patch.object(Path,'unlink',legacy_unlink),contextlib.redirect_stdout(io.StringIO()):
                collect.main()  # Missing old plots must not cause an exception.
                stale=output/'solver_iteration_time.png'
                stale.write_text('synthetic obsolete plot')
                collect.main()  # Existing old plots must also be removed.
                self.assertFalse(stale.exists())
            self.assertTrue((output/'report.md').is_file())


if __name__=='__main__': unittest.main()
