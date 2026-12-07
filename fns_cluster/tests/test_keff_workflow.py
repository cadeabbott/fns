"""Offline tests. All solver output fixtures are synthetic, not transport results."""
import contextlib
import csv
import hashlib
import io
import json
import math
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
STUDY=ROOT/'keff/parameter_study'
sys.path.insert(0,str(STUDY/'scripts'))
sys.path.insert(0,str(ROOT/'tools'))
import generate
import collect
import run_case
from partisn_io import read_partisn,input_cards


class GenerationTests(unittest.TestCase):
    def test_factorial_geometry_nested_profiles_and_library(self):
        manifest=json.loads((STUDY/'manifest.json').read_text())
        self.assertEqual(len(manifest['cases']),18)
        combinations=set(); meshes={}
        bm,bc,bz=read_partisn(ROOT/'templates/partisn/d2_reduced/input.inp')
        for case in manifest['cases']:
            path=STUDY/case['path']/'input.inp'
            self.assertEqual(path.read_text().splitlines()[0], '1     0     0')
            mesh,counts,zones=read_partisn(path); cards=input_cards(path)
            combinations.add((case['mesh'],case['energy_groups'],case['quadrature_order']))
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),case['input_sha256'])
            self.assertTrue(np.array_equal(zones,bz))
            self.assertTrue(all(np.allclose(x,y,rtol=0,atol=1e-11) for x,y in zip(mesh,bm)))
            self.assertLess(case['fine_cells'],1000000)
            self.assertEqual(int(np.prod([sum(c) for c in counts])),case['fine_cells'])
            self.assertNotIn('epsi',cards); self.assertNotIn('epso',cards)
            self.assertEqual(cards['gendir'],'"/usr/projects/data/nuclear/ndi/special/endf8_ss/gendir.ss"')
            blocks=re.split(r'^T\s*$',path.read_text(),flags=re.M)
            self.assertEqual(len(blocks),6)
            self.assertIn('gendir=',blocks[0])
            self.assertTrue(all('gendir=' not in block for block in blocks[1:]))
            self.assertIn('libname=endf8_ss',blocks[2])
            self.assertEqual(cards['libname'],'endf8_ss')
            self.assertEqual(cards['sshield'],'1'); self.assertEqual(cards['fissneut'],'1')
            self.assertEqual(int(cards['ngroup']),case['energy_groups']); self.assertEqual(int(cards['isn']),case['quadrature_order'])
            self.assertEqual(cards['ievt'],'1'); self.assertEqual(cards['ith'],'0')
            meshes[case['mesh']]=counts
        self.assertEqual(len(combinations),18)
        for a,b in [('coarse','medium'),('medium','fine')]:
            self.assertTrue(all(np.all(y%x==0) for x,y in zip(meshes[a],meshes[b])))
        # The axial fuel intervals are exactly 10.16 cm long.
        mask=np.isclose(np.diff(bm[2]),10.16)
        for name,n in [('coarse',1),('medium',2),('fine',4)]: self.assertTrue(np.all(meshes[name][2][mask]==n))

    def test_cassette_crops_include_frame_and_rear_fuel(self):
        from render_meshes import cassette_views
        from reference_geometry import read_deck,box
        deck=read_deck(ROOT/'templates/mcnp/m2_reduced/input.inp')
        views,limits=cassette_views(deck)
        for view,lim in zip(views,limits):
            h,v,normal,position=view
            np.testing.assert_allclose(lim,[box(deck,72)[h],box(deck,72)[v]])
            for fuel in (11,12,31):
                b=box(deck,fuel)
                self.assertLessEqual(lim[0][0],b[h,0]); self.assertGreaterEqual(lim[0][1],b[h,1])
                self.assertLessEqual(lim[1][0],b[v,0]); self.assertGreaterEqual(lim[1][1],b[v,1])
        self.assertTrue(box(deck,31)[1,0]<views[2][3]<box(deck,31)[1,1])

    def test_reproducible_and_conflicting_regeneration_refused(self):
        with tempfile.TemporaryDirectory() as tmp,contextlib.redirect_stdout(io.StringIO()):
            dest=Path(tmp)
            generate.generate(dest)
            original=(dest/'manifest.json').read_bytes()
            self.assertEqual(original,(STUDY/'manifest.json').read_bytes())
            generate.generate(dest)
            target=dest/'cases/coarse_g030_s08/input.inp'
            target.write_text('modified input: preserve this\n')
            with self.assertRaises(FileExistsError): generate.generate(dest)
            self.assertEqual(target.read_text(),'modified input: preserve this\n')
            self.assertEqual((dest/'manifest.json').read_bytes(),original)


class ParserTests(unittest.TestCase):
    def setUp(self):
        self.config=json.loads((STUDY/'scripts/parser_config.json').read_text())

    def test_known_summary_fortran_exponent_and_ambiguity(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)
            (d/'outp').write_text('iteration keff 1.2\n summary integral-k-eff 9.8765D-01\n')
            r=collect.parse_outputs(d,self.config)
            self.assertAlmostEqual(r['keff'],.98765)
            self.assertEqual(r['convergence'],'unverified')
            (d/'stdout.txt').write_text(' summary integral-k-eff 9.8765e-01\n')
            self.assertFalse(collect.parse_outputs(d,self.config)['ambiguous'])
            (d/'stdout.txt').write_text(' summary integral-k-eff 0.888\n')
            self.assertTrue(collect.parse_outputs(d,self.config)['ambiguous'])
            self.assertIsNone(collect.parse_outputs(d,self.config)['keff'])

    def test_solver_iteration_timing_spacing_duplicates_and_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp); output=d/'outp'
            for line,value in [(' PARTISN solver iteration time       =    99.093 seconds',99.093),
                               ('\tPARTISN solver iteration time\t=\t1.200 seconds  ',1.2),
                               (' PARTISN solver iteration time = 0.000 seconds',0.0)]:
                output.write_text(line+'\n')
                audit=collect.parse_outputs(d,self.config)
                self.assertEqual(audit['solver_iteration_time_status'],'parsed')
                self.assertEqual(audit['solver_iteration_seconds'],value)
                self.assertEqual(audit['solver_iteration_matches'][0]['line'],1)
            output.write_text(' PARTISN solver iteration time = 99.093 seconds\n')
            (d/'stdout.txt').write_text(output.read_text())
            audit=collect.parse_outputs(d,self.config)
            self.assertEqual(audit['solver_iteration_seconds'],99.093)
            self.assertEqual(len(audit['solver_iteration_matches']),2)
            (d/'stdout.txt').write_text(' PARTISN solver iteration time = 100.000 seconds\n')
            audit=collect.parse_outputs(d,self.config)
            self.assertEqual(audit['solver_iteration_time_status'],'ambiguous')
            self.assertIsNone(audit['solver_iteration_seconds'])
            (d/'stdout.txt').unlink()
            output.write_text('Total iteration time = 99.093 seconds\n PARTISN solver iteration time = 99.093 minutes\n')
            audit=collect.parse_outputs(d,self.config)
            self.assertEqual(audit['solver_iteration_time_status'],'not_found')
            self.assertIsNone(audit['solver_iteration_seconds'])
            output.write_text(' PARTISN solver iteration time = 99.093 seconds\n')
            old_config=dict(self.config); old_config.pop('solver_iteration_time_regex')
            self.assertEqual(collect.parse_outputs(d,old_config)['solver_iteration_seconds'],99.093)

    def test_failure_detection_and_no_iteration_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp); (d/'stdout.txt').write_text('iteration 99 keff = 0.98\nnot converged\n')
            r=collect.parse_outputs(d,self.config)
            self.assertIsNone(r['keff']); self.assertTrue(r['failures'])
            self.assertEqual(r['convergence'],'failure_detected')

    def test_no_results_remain_blank(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)
            shutil.copyfile(STUDY/'manifest.json',dest/'manifest.json')
            rows,audit=collect.collect(dest,'run_001',self.config,'fine_g250_s16')
            self.assertEqual(len(rows),18)
            self.assertTrue(all(r['keff']=='' and r['wall_seconds']=='' and r['status']=='not_run' for r in rows))
            self.assertEqual(collect.pairwise(rows),[])
            self.assertEqual(audit,{})


class ExecutionTests(unittest.TestCase):
    def fixture(self,d):
        manifest=json.loads((STUDY/'manifest.json').read_text())
        case=manifest['cases'][0]
        folder=d/case['path']; folder.mkdir(parents=True)
        gendir=d/'gendir.ss'; gendir.write_text('SYNTHETIC FIXTURE; NOT NUCLEAR DATA\n')
        text=(STUDY/case['path']/'input.inp').read_text().replace('/usr/projects/data/nuclear/ndi/special/endf8_ss/gendir.ss',str(gendir))
        (folder/'input.inp').write_text(text)
        case['input_sha256']=hashlib.sha256(text.encode()).hexdigest()
        (d/'manifest.json').write_text(json.dumps({'cases':[case]}))
        exe=d/'fake_solver'
        exe.write_text('#!'+sys.executable+'\nimport sys\nfrom pathlib import Path\nassert sys.argv[1] == "input.inp"\nassert Path("input.inp").is_file()\nPath("outp").write_text("SYNTHETIC TEST OUTPUT\\n summary integral-k-eff 9.8765D-01\\nFINAL FIXTURE CONVERGENCE\\n")\nprint("SYNTHETIC TEST ONLY")\nraise SystemExit(2 if "--fail" in sys.argv else 0)\n')
        exe.chmod(0o755)
        cfg=json.loads((STUDY/'slurm/resources.json').read_text())
        cfg.update(executable=str(exe),launcher=[])
        rp=d/'resources.json'; rp.write_text(json.dumps(cfg))
        return case,rp

    def test_run_timing_isolation_hash_and_failed_exit(self):
        with tempfile.TemporaryDirectory() as tmp,contextlib.redirect_stdout(io.StringIO()):
            d=Path(tmp); case,rp=self.fixture(d)
            self.assertEqual(run_case.run(d,rp,0,'synthetic_001'),0)
            run=d/case['path']/'raw/synthetic_001'
            meta=json.loads((run/'run.json').read_text())
            self.assertGreater(meta['wall_seconds'],0)
            self.assertEqual(meta['input_sha256'],case['input_sha256'])
            self.assertEqual(meta['command'],['./partisn_ln','input.inp'])
            cfg=json.loads((STUDY/'scripts/parser_config.json').read_text())
            rows,_=collect.collect(d,'synthetic_001',cfg,case['case_id'])
            self.assertAlmostEqual(rows[0]['keff'],.98765)
            self.assertEqual(rows[0]['status'],'parsed_review_convergence')
            self.assertEqual(rows[0]['delta_k_pcm'],0)
            self.assertEqual(rows[0]['solver_iteration_seconds'],'')
            self.assertEqual(rows[0]['solver_iteration_time_status'],'not_found')
            with (run/'outp').open('a') as f:
                f.write(' PARTISN solver iteration time = 99.093 seconds\n PARTISN solver iteration time = 100.000 seconds\n')
            rows,_=collect.collect(d,'synthetic_001',cfg,case['case_id'])
            self.assertEqual(rows[0]['solver_iteration_time_status'],'ambiguous')
            self.assertEqual(rows[0]['solver_iteration_seconds'],'')
            self.assertAlmostEqual(rows[0]['keff'],.98765)
            with self.assertRaises(FileExistsError): run_case.run(d,rp,0,'synthetic_001')
            rc=json.loads(rp.read_text()); rc['arguments'].append('--fail'); rp.write_text(json.dumps(rc))
            self.assertEqual(run_case.run(d,rp,0,'synthetic_002'),2)
            rows,_=collect.collect(d,'synthetic_002',cfg,case['case_id'])
            self.assertEqual(rows[0]['status'],'failed_exit'); self.assertEqual(rows[0]['keff'],'')
            (run/'input.inp').write_text('changed')
            rows,_=collect.collect(d,'synthetic_001',cfg,case['case_id'])
            self.assertEqual(rows[0]['status'],'input_hash_mismatch')

    def test_missing_executable_is_recorded(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp); case,rp=self.fixture(d)
            (d/'fake_solver').unlink()
            with self.assertRaises(FileNotFoundError): run_case.run(d,rp,0,'synthetic_missing')
            meta=json.loads((d/case['path']/'raw/synthetic_missing/run.json').read_text())
            self.assertEqual(meta['status'],'failed'); self.assertEqual(meta['returncode'],-1)
            self.assertIsNone(meta['wall_seconds'])

    def test_full_collection_report_pairwise_and_plots(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)
            manifest=json.loads((STUDY/'manifest.json').read_text())
            (d/'manifest.json').write_text(json.dumps(manifest))
            for case in manifest['cases']:
                run=d/case['path']/'raw/synthetic'; run.mkdir(parents=True)
                shutil.copy2(STUDY/case['path']/'input.inp',run/'input.inp')
                # Deliberately synthetic values only, isolated in TemporaryDirectory.
                value=.9+case['index']*.0001
                (run/'outp').write_text(f'SYNTHETIC OUTPUT ONLY\n summary integral-k-eff {value:.8f}\n PARTISN solver iteration time   =   {(case["index"]+1)*.125:.3f} seconds\nFIXTURE FINAL CONVERGENCE\n')
                meta={'input_sha256':case['input_sha256'],'status':'finished','returncode':0,
                      'wall_seconds':case['index']+1,'resources':{'ntasks':112,'cpus_per_task':1}}
                (run/'run.json').write_text(json.dumps(meta))
            config=json.loads((STUDY/'scripts/parser_config.json').read_text())
            config['convergence_regex']='^FIXTURE FINAL CONVERGENCE$'
            cp=d/'parser.json'; cp.write_text(json.dumps(config))
            rows,_=collect.collect(d,'synthetic',config,'fine_g250_s16')
            self.assertTrue(all(r['status']=='parsed' for r in rows))
            self.assertEqual(len(collect.pairwise(rows)),33)
            self.assertAlmostEqual(rows[0]['delta_k_pcm'],-170)
            self.assertEqual(rows[0]['solver_iteration_seconds'],.125)
            self.assertEqual(rows[0]['wall_seconds'],1)
            self.assertTrue(all(r['solver_iteration_time_ratio']!='' for r in collect.pairwise(rows)))
            out=d/'results'
            result=subprocess.run([sys.executable,str(STUDY/'scripts/collect.py'),'--study',str(d),
                                   '--config',str(cp),'--attempt','synthetic','--output',str(out)],universal_newlines=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertTrue((out/'report.md').is_file())
            self.assertEqual(len(list(out.glob('*.png'))),3)
            self.assertEqual(len(list(out.glob('*.pdf'))),3)
            with (out/'summary.csv').open() as stream:
                table=list(csv.DictReader(stream))
            self.assertEqual(table[0]['solver_iteration_seconds'],'0.125')
            self.assertEqual(table[0]['wall_seconds'],'1')
            self.assertEqual(table[0]['solver_iteration_time_status'],'parsed')
            self.assertIn('Solver iteration seconds',(out/'report.md').read_text())

    def test_submission_snapshot_and_collection_dependency(self):
        with tempfile.TemporaryDirectory(prefix='fns submission ') as tmp:
            d=Path(tmp); case,rp=self.fixture(d)
            (d/'slurm').mkdir()
            for name in ['job.sbatch','collect.sbatch']:
                shutil.copy2(STUDY/'slurm'/name,d/'slurm'/name)
            stub=d/'sbatch'
            stub.write_text('#!'+sys.executable+'\nimport json,os,sys\nwith open(os.environ["FNS_TEST_CAPTURE"],"a") as f: f.write(json.dumps(sys.argv[1:])+"\\n")\nprint("12345")\n')
            stub.chmod(0o755)
            capture=d/'captured.jsonl'
            env=os.environ.copy(); env['PATH']=str(d)+os.pathsep+env['PATH']; env['FNS_TEST_CAPTURE']=str(capture)
            result=subprocess.run([sys.executable,str(STUDY/'scripts/submit.py'),'--study',str(d),
                '--resources',str(rp),'--pilot','--account','synthetic-account','--collect-after','--submit'],env=env,universal_newlines=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            self.assertEqual(result.returncode,0,result.stderr)
            commands=[json.loads(line) for line in capture.read_text().splitlines()]
            self.assertEqual(len(commands),2)
            self.assertIn('--array=0%1',commands[0]); self.assertIn('--account=synthetic-account',commands[0])
            self.assertIn('--dependency=afterany:12345',commands[1])
            snapshots=list((d/'slurm/logs').glob('resources_*.json'))
            self.assertEqual(len(snapshots),1)
            self.assertEqual(json.loads(snapshots[0].read_text())['account'],'synthetic-account')

    def test_submission_dry_run_does_not_launch(self):
        r=subprocess.run([sys.executable,str(STUDY/'scripts/submit.py'),'--pilot','--collect-after'],universal_newlines=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        self.assertEqual(r.returncode,0,r.stderr)
        self.assertIn('--ntasks=112',r.stdout); self.assertIn('--mem=64G',r.stdout)
        self.assertIn('--time=08:00:00',r.stdout); self.assertIn('--array=0%1',r.stdout)
        self.assertIn('Dry run only',r.stdout)


if __name__=='__main__': unittest.main()
