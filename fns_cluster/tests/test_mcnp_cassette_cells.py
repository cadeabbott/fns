"""Evaluate MCNP Boolean cassette cells directly, independently of the converter."""
import sys,re,unittest
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from reference_geometry import read_deck,box,inside,incylinder
from partisn_io import read_partisn

class CassetteCellTests(unittest.TestCase):
    def test_written_materials_match_mcnp_boolean_cells(self):
        r=ROOT
        d=read_deck(r/'templates/mcnp/m2_reduced/input.inp')
        mesh,counts,zones=read_partisn(r/'templates/partisn/d2_reduced/input.inp')
        coords=[(e[:-1]+e[1:])/2 for e in mesh]
        z,y,x=np.meshgrid(coords[2],coords[1],coords[0],indexing='ij')
        ps=[x.ravel(),y.ravel(),z.ravel()]
        mask=inside(ps,box(d,81)); ps=[p[mask] for p in ps]
        pitch=np.diff(box(d,72),axis=1).ravel()
        indices=[np.floor((a-box(d,72)[i,0])/pitch[i]).astype(int) for i,a in enumerate(ps)]
        local=[a-idx*delta for a,idx,delta in zip(ps,indices,pitch)]
        u=d['loading'][indices[2],indices[1],indices[0]]
        expected=zones.ravel()[mask]
        matmap={100:1,101:2,102:3,103:4,104:5,105:6}
        for univ in [2,3,4,5]:
            choose=u==univ; p=[a[choose] for a in local]
            cellset={n:c for n,c in d['cells'].items() if re.search(r'\bu\s*=\s*'+str(univ)+r'\b',c)}
            surface_hit={}
            for number,(typ,values) in d['surfaces'].items():
                surface_hit[number]=inside(p,values.reshape(3,2)) if typ=='rpp' else incylinder(p,values)
            cache={}
            def region(number):
                if number in cache:return cache[number]
                c=cellset[number]; fields=c.split(maxsplit=3)
                expr=re.split(r'\b(?:u|imp|vol)\b',fields[3],maxsplit=1)[0].strip()
                tokens=re.findall(r'#\d+|[+-]?\d+|[:()]',expr)
                remainder=re.sub(r'#\d+|[+-]?\d+|[:()]|\s+','',expr)
                assert not remainder,(number,expr,remainder)
                cursor=0
                def union():
                    nonlocal cursor
                    result=intersection()
                    while cursor<len(tokens) and tokens[cursor]==':':
                        cursor+=1;result=result|intersection()
                    return result
                def intersection():
                    nonlocal cursor
                    result=np.ones(len(p[0]),dtype=bool)
                    while cursor<len(tokens) and tokens[cursor] not in [':',')']:
                        tok=tokens[cursor];cursor+=1
                        if tok=='(':
                            term=union();assert tokens[cursor]==')';cursor+=1
                        elif tok.startswith('#'):term=~region(int(tok[1:]))
                        else:
                            n=int(tok);term=surface_hit[abs(n)] if n<0 else ~surface_hit[n]
                        result=result&term
                    return result
                result=union();assert cursor==len(tokens)
                cache[number]=result;return result
            hits=np.zeros(len(p[0]),int); actual=np.zeros(len(p[0]),int)
            for number,c in cellset.items():
                hit=region(number); hits+=hit;actual[hit]=matmap[int(c.split()[1])]
            assert np.all(hits==1),(univ,np.unique(hits,return_counts=True))
            assert np.array_equal(actual,expected[choose]),(univ,np.sum(actual!=expected[choose]))
        
