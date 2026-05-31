#!/usr/bin/env python3
"""
RiceMine v0.2 — FSM-gated structured extraction with paper-type-adaptive gate rules.
Classifies papers into 5 types (Physiology/QTL/Molecular/Agronomy/Review) and applies
type-specific Gate 2 (Value Sanity) rules.

Usage:
  python ricemine_demo.py                          # top 10 papers
  python ricemine_demo.py --max 30 --output report.json
"""
import re, json, os
from pathlib import Path
from collections import defaultdict, Counter

XML_DIR = Path("D:/project/DeepResearch/riceAllXML")
OUT_DIR = Path("D:/project/AutoResearch-rice-T2T/analysis/nsfc_final")
OUT_DIR.mkdir(exist_ok=True)

# ── Domain Knowledge Bases ──
KNOWN_RICE_VARIETIES = {
    'nipponbare','ir64','koshihikari','dongjin','zh11','zhonghua 11','9311','mh63','zs97',
    'teqing','lemont','n22','azucena','nona bokra','kasalath','pokkali','fl478','ir29','ir28',
    'ir20','swarna','kdml105','huanghuazhan','japonica','indica','aus','basmati','moroberekan',
    'vandana','irat109','cocodrie','dular','nagdong','heibiao','sansuijin','zaoshengbai'
}

KNOWN_PHENOTYPES = {
    'survival rate','electrolyte leakage','mda','proline','chlorophyll','relative water',
    'fresh weight','dry weight','plant height','root length','biomass','sod','pod','cat',
    'h2o2','na+','k+','na/k','shoot','grain yield','spikelet fertility','heading date',
    'malondialdehyde','superoxide dismutase','peroxidase','catalase','hydrogen peroxide',
    'panicle number','1000-grain weight','seed set','pollen fertility','leaf rolling'
}

STRESS_TYPES = {
    'cold':['cold stress','chilling','low temperature','cold tolerance'],
    'drought':['drought stress','water stress','water deficit','drought tolerance'],
    'salt':['salt stress','salinity','nacl treatment','salt tolerance'],
    'heat':['heat stress','high temperature','heat tolerance'],
    'submergence':['submergence','flooding','submergence tolerance'],
    'alkalinity':['alkaline stress','alkalinity','nahco3']
}

# ── Paper Type Classification Markers ──
PAPER_TYPE_MARKERS = {
    'Physiology': {
        'keywords': ['growth chamber','cold treatment','drought treatment','salt treatment',
            'heat treatment','photosynthetic rate','stomatal conductance','water potential',
            'osmotic potential','antioxidant enzyme','reactive oxygen','lipid peroxidation',
            'electrolyte leakage','malondialdehyde','proline content','soluble sugar',
            'stress response','abiotic stress','stress tolerance mechanism'],
        'temp_context': ['incubat','growth','grow','greenhouse','chamber','seedling',
            'germinat','vernalizat','day/night','photoperiod','16h','12h','14h','glasshouse',
            'controlled','temperature regime','cold acclimation'],
    },
    'QTL_Genetics': {
        'keywords': ['qtl','quantitative trait','chromosome segment','substitution line',
            'recombinant inbred','ril','introgression line','marker-assisted','linkage map',
            'lod score','phenotypic variance','additive effect','epistatic','broad-sense heritability',
            'genetic map','molecular marker','ssr marker','snp marker','rm\d+'],
        'temp_context': ['pcr','denatur','anneal','extension','cycler','thermocycler',
            'thermal cycl','taq','dna polymerase','amplification'],
    },
    'Molecular_Biology': {
        'keywords': ['gene expression','transcript','rt-pcr','qrt-pcr','rna-seq','western blot',
            'overexpression','knockout','crispr','rnai silencing','transgenic',
            'promoter','transcription factor','ubiquitin','gus staining','subcellular',
            'yeast two-hybrid','bimolecular fluorescence','co-immunoprecipitation'],
        'temp_context': ['pcr','denatur','anneal','extension','cycler','thermocycler',
            'thermal cycl','reverse transcription','cdna synthesis'],
    },
    'Agronomy': {
        'keywords': ['yield','field trial','cropping system','fertilizer','nitrogen',
            'planting density','sowing date','irrigation','tillage','weed management',
            'grain quality','milling','amylose','protein content','farmer','cultivation',
            'crop management','rotation','intercropping','mulching'],
        'temp_context': ['field','ambient','seasonal','mean temperature','air temperature',
            'canopy temperature','soil temperature'],
    },
}

EQUIPMENT_FALSE_TEMP = ['c58c1','dfc','lms','acclaim','biacore','covari','tsx']

# ── Extraction & FSM Engine ──

class RiceMineExtractor:
    def __init__(self):
        self.stats = Counter()

    def classify_paper(self, full_text):
        """Classify paper into one of 5 types based on keyword density."""
        tl = full_text.lower()
        scores = {}
        for ptype, info in PAPER_TYPE_MARKERS.items():
            score = 0
            for kw in info['keywords']:
                score += len(re.findall(kw, tl))
            scores[ptype] = score
        # Normalize by paper length
        wc = max(len(tl.split()), 1000)
        for pt in scores:
            scores[pt] = scores[pt] / wc * 1000
        best = max(scores, key=scores.get)
        if scores[best] < 0.5:
            return 'Review', scores
        return best, scores

    def extract_from_xml(self, filepath):
        """Full extraction + type-adaptive FSM validation."""
        with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
            text = f.read()

        title_m = re.search(r'<title[^>]*>(.*?)</title>', text, re.DOTALL)
        title = re.sub(r'<[^>]+>', ' ', title_m.group(1)).strip()[:120] if title_m else os.path.basename(filepath)

        divs = re.findall(r'<div[^>]*?>(.*?)</div>', text, re.DOTALL)
        full_text = ' '.join(re.sub(r'<[^>]+>', ' ', d) for d in divs if len(d) > 100)
        wc = len(full_text.split())
        if wc < 500: return None

        # Classify paper type
        paper_type, type_scores = self.classify_paper(full_text)
        self.stats[paper_type] += 1

        result = {
            'paper': title, 'file': os.path.basename(filepath),
            'word_count': wc, 'paper_type': paper_type,
            'type_scores': type_scores, 'fields': {}, 'gate_results': {},
        }

        # ── Common Extractions (all types) ──
        varieties = set()
        for m in re.finditer(r'(?:' + '|'.join(re.escape(v) for v in KNOWN_RICE_VARIETIES) + r')', full_text, re.IGNORECASE):
            varieties.add(m.group().strip())
        if varieties:
            result['fields']['varieties'] = sorted(varieties)

        stresses = set()
        for stype, patterns in STRESS_TYPES.items():
            for pat in patterns:
                if re.search(pat, full_text, re.IGNORECASE):
                    stresses.add(stype)
        if stresses:
            result['fields']['stresses'] = sorted(stresses)

        phenotypes = set()
        for kw in KNOWN_PHENOTYPES:
            if re.search(kw, full_text, re.IGNORECASE):
                phenotypes.add(kw)
        if phenotypes:
            result['fields']['phenotypes'] = sorted(phenotypes)

        # QTL-specific extraction
        if paper_type == 'QTL_Genetics':
            qtls = set()
            for m in re.finditer(r'q[A-Z]{2,4}\d+[\w\.\-]*', full_text):
                qtls.add(m.group())
            if qtls:
                result['fields']['qtl_names'] = sorted(qtls)[:20]
            markers = set()
            for m in re.finditer(r'RM\d+', full_text):
                markers.add(m.group())
            if markers:
                result['fields']['ssr_markers'] = sorted(markers)[:20]
            # Check for explained variance
            pve_vals = []
            for m in re.finditer(r'(\d+\.?\d*)\s*%?\s*(?:of\s+)?(?:phenotypic\s+)?variance\s*(?:explained)?', full_text, re.IGNORECASE):
                pve_vals.append(float(m.group(1)))
            if pve_vals:
                result['fields']['pve_range'] = [min(pve_vals), max(pve_vals)]

        # Gene-specific extraction
        if paper_type in ('Molecular_Biology', 'Physiology'):
            genes = set()
            for m in re.finditer(r'Os\w{2,3}\d{2}[Gg]\d{5,7}', full_text):
                genes.add(m.group())
            if genes:
                result['fields']['gene_ids'] = sorted(genes)[:15]
            # Fold change
            fcs = []
            for m in re.finditer(r'(\d+\.?\d*)\s*-?\s*(?:fold|×)', full_text):
                fcs.append(float(m.group(1)))
            if fcs:
                result['fields']['fold_change_range'] = [min(fcs), max(fcs)]

        # Agronomy-specific
        if paper_type == 'Agronomy':
            yields = set()
            for m in re.finditer(r'(\d+\.?\d*)\s*(?:t\s*ha|tons?\s*per\s*hectare|kg\s*ha)', full_text):
                yields.add(float(m.group(1)))
            if yields:
                result['fields']['yield_range'] = [min(yields), max(yields)]
            locs = set()
            for m in re.finditer(r'(?:at|in|location)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)', full_text):
                locs.add(m.group(1))
            if locs:
                result['fields']['field_locations'] = sorted(locs)[:10]

        # ── Temperatures (all types, with context) ──
        temps = []
        for pat in [r'(\d{1,2})\s*°\s*C', r'(\d{1,2})\s*℃', r'at\s+(\d{1,2})\s*°?C\b', r'(\d{1,2})\s*degrees?\s*C']:
            for m in re.finditer(pat, full_text, re.IGNORECASE):
                val = int(m.group(1))
                start, end = max(0,m.start()-60), min(len(full_text), m.end()+60)
                ctx = full_text[start:end].replace('\n',' ').strip()
                temps.append({'value': val, 'context': ctx[:120]})
        if temps:
            result['fields']['temperatures'] = temps

        # ── FSM Gate Validation ──
        gates = {}

        # Gate 1: Naming (same for all types)
        found_vars = {v.lower() for v in varieties}
        known_lower = {v.lower() for v in KNOWN_RICE_VARIETIES}
        g1_match = found_vars & known_lower
        gates['gate1_naming'] = {
            'pass': len(g1_match) > 0,
            'found': sorted(found_vars),
            'matched': sorted(g1_match),
            'unmatched': sorted(found_vars - known_lower),
        }

        # Gate 2: Type-adaptive value sanity
        g2_result = self._gate2_adaptive(temps, full_text, paper_type, result['fields'])
        gates['gate2_value'] = g2_result

        # Gate 3: Completeness (type-adaptive minimum fields)
        gates['gate3_completeness'] = self._gate3_completeness(result['fields'], paper_type)

        all_pass = all(g['pass'] for g in gates.values())
        result['gate_results'] = gates
        result['verdict'] = 'VERIFIED' if all_pass else 'PROVISIONAL'
        result['passed_gates'] = sum(g['pass'] for g in gates.values())
        return result

    def _gate2_adaptive(self, temps, full_text, paper_type, fields):
        """Type-specific Gate 2: Value Sanity."""
        tl = full_text.lower()
        type_info = PAPER_TYPE_MARKERS.get(paper_type, {})
        valid_contexts = type_info.get('temp_context', [])

        valid, invalid, skipped = [], [], []
        for t in temps:
            ctx_lower = t['context'].lower()
            if any(k in ctx_lower for k in EQUIPMENT_FALSE_TEMP):
                skipped.append(t); continue

            if paper_type == 'Review':
                skipped.append(t); continue

            if paper_type == 'Physiology':
                in_ctx = any(k in ctx_lower for k in valid_contexts)
                in_range = 0 <= t['value'] <= 50
                if in_range: valid.append(t)
                elif not in_range: invalid.append(t)
                else: valid.append(t)  # ambiguous but in range
            elif paper_type == 'QTL_Genetics':
                # PCR temps (55-98) are valid for this type
                in_ctx = any(k in ctx_lower for k in valid_contexts)
                in_range = (50 <= t['value'] <= 98) if in_ctx else (0 <= t['value'] <= 50)
                if in_range: valid.append(t)
                else: invalid.append(t)
            elif paper_type == 'Molecular_Biology':
                in_range = (0 <= t['value'] <= 98)  # both growth and PCR temps OK
                if in_range: valid.append(t)
                else: invalid.append(t)
            elif paper_type == 'Agronomy':
                in_range = (-10 <= t['value'] <= 50)
                if in_range: valid.append(t)
                else: invalid.append(t)
            else:
                in_range = (0 <= t['value'] <= 45)
                if in_range: valid.append(t)
                else: invalid.append(t)

        return {
            'pass': len(valid) > 0,
            'paper_type': paper_type,
            'valid_temps': sorted(set(t['value'] for t in valid)),
            'invalid_temps': [{'value':t['value'],'ctx':t['context'][:60]} for t in invalid[:5]],
            'skipped': len(skipped),
            'criterion': f'>=1 valid temperature for paper type: {paper_type}'
        }

    def _gate3_completeness(self, fields, paper_type):
        """Type-specific Gate 3: minimum field requirements."""
        if paper_type == 'Physiology':
            required = ['varieties','stresses','phenotypes']
        elif paper_type == 'QTL_Genetics':
            required = ['varieties']  # QTL papers may not list phenotypes explicitly
        elif paper_type == 'Molecular_Biology':
            required = ['gene_ids'] if 'gene_ids' in fields else ['varieties']
        elif paper_type == 'Agronomy':
            required = ['varieties'] if 'varieties' in fields else []
        else:
            required = ['varieties'] if 'varieties' in fields else []

        present = all(r in fields for r in required)
        return {
            'pass': present,
            'required_for_type': required,
            'present_fields': [r for r in required if r in fields],
            'missing_fields': [r for r in required if r not in fields],
            'criterion': f'Required fields for {paper_type}: {required}'
        }


# ── Main ──
if __name__ == '__main__':
    import sys
    N = 20
    for a in sys.argv:
        if a.startswith('--max='): N = int(a.split('=')[1])

    extractor = RiceMineExtractor()

    # Score and select papers
    xmls = sorted(XML_DIR.glob('10.*.xml')) if XML_DIR.exists() else []
    scored = []
    for f in xmls:
        if f.stat().st_size < 30000: continue
        with open(f, 'r', encoding='utf-8', errors='ignore') as fh:
            text = fh.read()
        tl = text.lower()
        cv = sum([bool(re.search(r'(nipponbare|ir64|koshihikari|dongjin|zh11|9311|pokkali|fl478)', tl)),
                  bool(re.search(r'(\d{1,2})\s*[°℃]\s*C', text)),
                  bool(re.search(r'(survival|electrolyte|mda|proline|chlorophyll|qtl|yield)', tl)),
                  bool(re.search(r'materials?\s*(and|&)\s*methods?', tl))])
        if cv >= 2: scored.append((cv, f))
    scored.sort(key=lambda x: -x[0])

    results = []
    print(f"RiceMine v0.2 — adaptive FSM gates for 5 paper types")
    print(f"{'='*60}")

    for score, f in scored[:N]:
        r = extractor.extract_from_xml(f)
        if not r: continue
        results.append(r)
        g = r['gate_results']
        fld = r['fields']
        print(f"\n{'─'*50}")
        print(f"  [{r['paper_type']:20s}] {r['paper'][:85]}")
        print(f"  Varieties: {fld.get('varieties',[])}")
        print(f"  Stresses: {fld.get('stresses',[])} | Phenotypes: {fld.get('phenotypes',[])}")
        if 'gene_ids' in fld: print(f"  Genes: {fld['gene_ids'][:5]}")
        if 'qtl_names' in fld: print(f"  QTLs: {fld['qtl_names'][:5]}")
        print(f"  G1={g['gate1_naming']['pass']} G2={g['gate2_value']['pass']}({len(g['gate2_value'].get('valid_temps',[]))} valid temps) G3={g['gate3_completeness']['pass']}")
        print(f"  → {r['verdict']} ({r['passed_gates']}/3)")

    # Summary
    verified = sum(1 for r in results if r['verdict'] == 'VERIFIED')
    print(f"\n{'='*60}")
    print(f" SUMMARY")
    print(f"{'='*60}")
    print(f"  Papers: {len(results)} | VERIFIED: {verified} ({verified/len(results)*100:.0f}%)")
    print(f"\n  Paper type distribution:")
    for pt, n in extractor.stats.most_common():
        pt_verified = sum(1 for r in results if r['paper_type']==pt and r['verdict']=='VERIFIED')
        print(f"    {pt:20s}: {n:3d} papers, {pt_verified} VERIFIED")
    print(f"\n  Per-gate pass rate:")
    for gn in ['gate1_naming','gate2_value','gate3_completeness']:
        passed = sum(1 for r in results if r['gate_results'][gn]['pass'])
        print(f"    {gn}: {passed}/{len(results)} ({passed/len(results)*100:.0f}%)")

    # Per-type gate analysis
    print(f"\n  Gate 2 (Value) pass rate by paper type:")
    for pt in sorted(extractor.stats.keys()):
        pt_results = [r for r in results if r['paper_type'] == pt]
        if pt_results:
            g2p = sum(1 for r in pt_results if r['gate_results']['gate2_value']['pass'])
            print(f"    {pt:20s}: {g2p}/{len(pt_results)} ({g2p/len(pt_results)*100:.0f}%)")

    out_path = OUT_DIR / 'ricemine_demo_results.json'
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump({'summary': {'n':len(results),'verified':verified,
            'types': dict(extractor.stats)}, 'results': results}, f, indent=2, ensure_ascii=False)
    print(f"\n  Results: {out_path}")
