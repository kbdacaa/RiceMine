#!/usr/bin/env python3
"""
RiceMine batch extraction: full FSM-gated extraction on 403 papers
with backbone variety × stress mentions. Outputs verified structured matrix.
"""
import re, json, os
from pathlib import Path
from collections import defaultdict, Counter
import time

XML_DIR = Path("D:/project/DeepResearch/riceAllXML")
OUT_DIR = Path("D:/project/AutoResearch-rice-T2T/analysis/nsfc_final")
OUT_DIR.mkdir(exist_ok=True)

# ── Knowledge Bases ──
VAR_ALIASES = {
    'MH63':['minghui 63','minghui63','mh63','mh63rs3'],
    'IR64':['ir64','ir 64','ir-64'],
    'ZS97':['zhenshan 97','zhenshan97','zs97','zs97rs3'],
    'N22':['n22','n 22','nagina 22'],
    '9311':['9311','93-11'],
    'Teqing':['teqing'],
    'NJ':['nanjing 11','nanjing11','nj11','nj'],
    'AZUCENA':['azucena'],
    'KYG':['kyg'],
    'Nipponbare':['nipponbare','nip','npb'],
    'Koshihikari':['koshihikari','koshi'],
    'ZH11':['zhonghua 11','zhonghua11','zh11'],
    'Lemont':['lemont'],
    'Fujisaka5':['fujisaka 5','fujisaka5'],
    'LIMA':['lima'],
    'CMeo':['chao meo'],
    'NONA_BOKRA':['nona bokra','nonabokra'],
    'ARC':['arc 10497'],
    'PR106':['pr 106'],
    'Kasalath':['kasalath'],
    'Dular':['dular'],
    'Moroberekan':['moroberekan'],
    'Vandana':['vandana'],
    'IRAT109':['irat109'],
    'Cocodrie':['cocodrie'],
    'Swarna':['swarna'],
    'Pokkali':['pokkali'],
    'FL478':['fl478'],
    'IR29':['ir29'],
    'IR28':['ir28'],
    'IR20':['ir20'],
    'IR72':['ir72'],
    'KDML105':['kdml105','kdml 105'],
    'Huanghuazhan':['huanghuazhan'],
    'Basmati':['basmati'],
    'Nagdong':['nagdong'],
}

STRESS_KW = {
    'cold': ['cold','chilling'],
    'drought': ['drought','water stress','water deficit'],
    'heat': ['heat','high temperature'],
    'salt': ['salt','salinity','nacl'],
    'submergence': ['submergence','flooding','waterlogging'],
    'disease': ['blast','bacterial blight','sheath blight','planthopper','rice tungro','brown planthopper'],
    'heavy_metal': ['cadmium','arsenic','lead','mercury','cd stress','heavy metal'],
}

PHENOTYPE_TERMS = [
    'survival rate','electrolyte leakage','mda','proline','chlorophyll','relative water',
    'fresh weight','dry weight','plant height','root length','biomass','sod','pod','cat',
    'h2o2','na+','k+','na/k','shoot','grain yield','spikelet fertility','heading date',
    'malondialdehyde','superoxide dismutase','peroxidase','catalase','hydrogen peroxide',
    'panicle number','1000-grain weight','seed set','pollen fertility','leaf rolling',
    'photosynthetic rate','stomatal conductance','water potential','osmotic potential',
    'membrane stability','cell membrane','lipid peroxidation','soluble sugar','soluble protein',
    'abscisic acid','aba','jasmonic acid','salicylic acid','antioxidant','reactive oxygen','ros',
]

# ── Paper-Type Classifier ──
PAPER_TYPE_MARKERS = {
    'Physiology': ['growth chamber','cold treatment','drought treatment','salt treatment',
        'heat treatment','photosynthetic rate','stomatal conductance','water potential',
        'electrolyte leakage','malondialdehyde','proline content','antioxidant enzyme',
        'reactive oxygen','lipid peroxidation','abiotic stress','stress response'],
    'QTL_Genetics': ['qtl','quantitative trait','chromosome segment','substitution line',
        'recombinant inbred','ril','introgression line','marker-assisted',
        'lod score','phenotypic variance','additive effect','linkage map',
        'molecular marker','ssr marker','snp marker'],
    'Molecular_Biology': ['gene expression','overexpression','knockout','crispr',
        'rnai','transgenic','promoter','transcription factor',
        'rt-pcr','qrt-pcr','rna-seq','western blot'],
    'Agronomy': ['yield','field trial','fertilizer','nitrogen','planting density',
        'irrigation','tillage','grain quality','cropping system','cultivation'],
}

def classify_paper(text):
    tl = text.lower(); wc = max(len(tl.split()),1000)
    scores = {}
    for pt, kws in PAPER_TYPE_MARKERS.items():
        scores[pt] = sum(tl.count(k) for k in kws) / wc * 1000
    best = max(scores, key=scores.get)
    return best if scores[best] > 0.3 else 'Review'

def get_temps(text):
    temps = []
    for pat in [r'(\d{1,2})\s*°\s*C', r'(\d{1,2})\s*℃', r'at\s+(\d{1,2})\s*°?C\b', r'(\d{1,2})\s*degrees?\s*C']:
        for m in re.finditer(pat, text, re.IGNORECASE):
            v = int(m.group(1))
            start, end = max(0,m.start()-70), min(len(text), m.end()+70)
            ctx = text[start:end].replace('\n',' ').strip()
            temps.append({'value':v, 'context':ctx[:100]})
    return temps

def extract_paper(filepath):
    """Full RiceMine extraction + FSM validation on one paper."""
    with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
        text = f.read()

    divs = re.findall(r'<div[^>]*?>(.*?)</div>', text, re.DOTALL)
    full_text = ' '.join(re.sub(r'<[^>]+>', ' ', d) for d in divs if len(d) > 100)
    tl = full_text.lower()
    wc = len(full_text.split())
    if wc < 1000: return None

    title_m = re.search(r'<title[^>]*>(.*?)</title>', text, re.DOTALL)
    title = re.sub(r'<[^>]+>', ' ', title_m.group(1)).strip()[:120] if title_m else os.path.basename(filepath)

    ptype = classify_paper(full_text)

    # Extract varieties
    varieties = set()
    for var, aliases in VAR_ALIASES.items():
        if any(re.search(r'\b'+re.escape(a)+r'\b', tl) for a in aliases):
            varieties.add(var)

    # Extract stresses
    stresses = set()
    for s, kws in STRESS_KW.items():
        if any(re.search(r'\b'+kw+r'\b', tl) for kw in kws):
            stresses.add(s)

    if not varieties or not stresses:
        return {'paper':title, 'file':os.path.basename(filepath), 'type':ptype, 'wc':wc,
                'varieties':sorted(varieties), 'stresses':sorted(stresses), 'skip':True}

    # Extract phenotypes
    phenotypes = set()
    for kw in PHENOTYPE_TERMS:
        if re.search(kw, tl):
            phenotypes.add(kw)

    # Extract temperatures
    temps = get_temps(text)

    # ── FSM Gates ──
    gates = {}

    # G1: Naming — all varieties in known DB
    known_lower = {v.lower() for v in VAR_ALIASES}
    found_lower = {v.lower() for v in varieties}
    gates['g1_naming'] = len(found_lower & known_lower) > 0

    # G2: Value — at least one valid temperature
    pcr_ctx = ['pcr','denatur','anneal','extension','cycler','thermocycler','thermal cycl']
    equip_false = ['c58c1','dfc','lms','acclaim','biacore','covari']
    valid_t = []
    for t in temps:
        tc = t['context'].lower()
        if any(e in tc for e in equip_false): continue
        if ptype == 'QTL_Genetics':
            if any(p in tc for p in pcr_ctx) and 50<=t['value']<=98: valid_t.append(t)
            elif 0<=t['value']<=50: valid_t.append(t)
        elif ptype == 'Molecular_Biology':
            if 0<=t['value']<=98: valid_t.append(t)
        elif ptype == 'Agronomy':
            if -10<=t['value']<=50: valid_t.append(t)
        else:
            if 0<=t['value']<=50: valid_t.append(t)
    gates['g2_value'] = len(valid_t) > 0
    gates['g2_valid_temps'] = sorted(set(t['value'] for t in valid_t))

    # G3: Completeness
    gates['g3_complete'] = len(varieties) > 0 and len(stresses) > 0 and len(phenotypes) > 0

    all_pass = all(gates.get(g,False) for g in ['g1_naming','g2_value','g3_complete'])

    return {
        'paper': title, 'file': os.path.basename(filepath), 'type': ptype, 'wc': wc,
        'varieties': sorted(varieties), 'stresses': sorted(stresses),
        'phenotypes': sorted(phenotypes),
        'temps': sorted(set(t['value'] for t in valid_t)) if valid_t else [],
        'n_temps': len(temps), 'n_valid_temps': len(valid_t),
        'gates': gates, 'verdict': 'VERIFIED' if all_pass else 'PROVISIONAL',
        'skip': False,
    }


# ── MAIN ──
print("RiceMine Batch — 403 papers")
print("=" * 50)

# Get the 403 papers (identified from previous scan)
xmls = sorted(XML_DIR.glob('10.*.xml'))
results = []
verified = 0; total = 0; skipped = 0
t0 = time.time()

for f in xmls:
    if f.stat().st_size < 15000: continue
    total += 1
    if total > 1000: break

    r = extract_paper(f)
    if not r: continue
    if r.get('skip'):
        skipped += 1
        continue
    results.append(r)
    if r['verdict'] == 'VERIFIED': verified += 1

    if len(results) % 50 == 0 or len(results) == 1:
        elapsed = time.time() - t0
        eta = elapsed / len(results) * (403 - len(results)) if len(results) > 0 else 0
        print(f"  [{len(results)}/403] {verified} VERIFIED | {elapsed:.0f}s | ETA ~{eta/60:.0f}m")

elapsed = time.time() - t0
print(f"\n{'='*50}")
print(f" COMPLETE: {len(results)} papers in {elapsed/60:.1f}m")
print(f" VERIFIED: {verified}/{len(results)} ({verified/len(results)*100:.0f}%)")
print(f" Skipped (no var/stress): {skipped}")

# Per-type stats
type_stats = Counter(r['type'] for r in results)
print(f"\n By paper type:")
for pt in sorted(type_stats.keys(), key=lambda x: -type_stats[x]):
    pr = [r for r in results if r['type']==pt]
    pv = sum(1 for r in pr if r['verdict']=='VERIFIED')
    print(f"    {pt:20s}: {len(pr):3d} papers, {pv:3d} VERIFIED ({pv/len(pr)*100:.0f}%)")

# Build VERIFIED backbone×stress matrix
matrix = defaultdict(lambda: defaultdict(int))
for r in results:
    if r['verdict'] != 'VERIFIED': continue
    for v in r['varieties']:
        for s in r['stresses']:
            matrix[v][s] += 1

# Only keep backbone varieties
backbone = ['Nipponbare','IR64','Kasalath','AZUCENA','Koshihikari','9311',
    'MH63','ZS97','Teqing','Lemont','N22','NONA_BOKRA','ZH11','NJ',
    'KYG','ARC','CMeo','Fujisaka5','LIMA']
bb_vars = [v for v in backbone if v in matrix]
print(f"\n Backbone varieties in VERIFIED matrix: {len(bb_vars)}/{len(backbone)}")

# Save
output = {
    'summary': {
        'n_papers_scanned': total,
        'n_extracted': len(results),
        'n_verified': verified,
        'verify_rate': round(verified/len(results)*100,1) if results else 0,
        'by_type': dict(type_stats),
        'elapsed_min': round(elapsed/60,1),
    },
    'backbone_matrix': {v: dict(matrix[v]) for v in bb_vars},
    'results': results,
}
out_path = OUT_DIR / 'ricemine_batch_403_results.json'
with open(out_path, 'w', encoding='utf-8') as f:
    json.dump(output, f, indent=2, ensure_ascii=False)
print(f"\nSaved: {out_path}")
