#!/usr/bin/env python3
"""Convert markdown to Word document — line-by-line parser. Robust against complex formatting."""
from docx import Document
from docx.shared import Pt, Cm, RGBColor
import re, os

doc = Document()
for s in doc.sections:
    s.top_margin = Cm(2.54); s.bottom_margin = Cm(2.54)
    s.left_margin = Cm(3.18); s.right_margin = Cm(3.18)

style = doc.styles['Normal']
style.font.name = '宋体'; style.font.size = Pt(12)
style.paragraph_format.line_spacing = 1.5; style.paragraph_format.space_after = Pt(4)

for lv, sz in [(1,16),(2,14),(3,13),(4,12)]:
    hs = doc.styles[f'Heading {lv}']
    hs.font.name = '黑体'; hs.font.color.rgb = RGBColor(0,0,0); hs.font.size = Pt(sz)

def add_formatted_para(doc, text):
    """Add paragraph with **bold**, *italic*, `code` inline formatting."""
    p = doc.add_paragraph()
    parts = re.split(r'(\*\*.*?\*\*|\*[^*].*?[^*]\*|`[^`]+`)', text)
    for part in parts:
        if part.startswith('**') and part.endswith('**'):
            run = p.add_run(part[2:-2]); run.bold = True
        elif part.startswith('*') and part.endswith('*'):
            run = p.add_run(part[1:-1]); run.italic = True
        elif part.startswith('`') and part.endswith('`'):
            run = p.add_run(part[1:-1])
            run.font.name = 'Consolas'; run.font.size = Pt(10)
        else:
            p.add_run(part)
    return p

with open('D:/project/AutoResearch-rice-T2T/manuscripts/master_thesis_proposal_v2.md', 'r', encoding='utf-8') as f:
    lines = f.readlines()

i = 0; in_code = False; code_buf = []; in_table = False; table_rows = []
para_buf = []  # collect multi-line paragraphs

def flush_para():
    global para_buf
    if para_buf:
        text = ' '.join(para_buf)
        add_formatted_para(doc, text)
        para_buf = []

def flush_table():
    global table_rows, in_table
    if table_rows and len(table_rows) >= 1:
        ncols = max(len(r) for r in table_rows)
        table = doc.add_table(rows=len(table_rows), cols=ncols, style='Table Grid')
        for ri, rd in enumerate(table_rows):
            for ci, ct in enumerate(rd):
                if ci < ncols:
                    table.rows[ri].cells[ci].text = ct
                    for pp in table.rows[ri].cells[ci].paragraphs:
                        for run in pp.runs:
                            run.font.size = Pt(9)
        doc.add_paragraph()
    table_rows = []; in_table = False

while i < len(lines):
    line = lines[i].rstrip()

    # Skip frontmatter
    if i == 0 and line == '---':
        i += 1
        while i < len(lines) and lines[i].strip() != '---':
            i += 1
        i += 1; continue

    # Code fence
    if line.startswith('```'):
        flush_para(); flush_table()
        if not in_code:
            in_code = True; code_buf = []
        else:
            in_code = False
            if code_buf:
                p = doc.add_paragraph(); p.paragraph_format.left_indent = Cm(1)
                run = p.add_run('\n'.join(code_buf))
                run.font.name = 'Consolas'; run.font.size = Pt(9)
            code_buf = []
        i += 1; continue

    if in_code:
        code_buf.append(line); i += 1; continue

    # Headings
    if line.startswith('# ') and not line.startswith('## '):
        flush_para(); flush_table()
        doc.add_heading(line[2:].strip(), level=1); i += 1; continue
    if line.startswith('## '):
        flush_para(); flush_table()
        doc.add_heading(line[3:].strip(), level=2); i += 1; continue
    if line.startswith('### '):
        flush_para(); flush_table()
        doc.add_heading(line[4:].strip(), level=3); i += 1; continue
    if line.startswith('#### '):
        flush_para(); flush_table()
        doc.add_heading(line[5:].strip(), level=4); i += 1; continue

    # Horizontal rule
    if line == '---':
        flush_para(); flush_table(); i += 1; continue

    # Table row
    if line.startswith('|') and line.endswith('|'):
        flush_para()
        cells = [c.strip() for c in line.split('|')[1:-1]]
        # Skip separator row
        if all(re.match(r'^[-: ]+$', c) for c in cells):
            i += 1; continue
        if not in_table: in_table = True; table_rows = []
        table_rows.append(cells)
        i += 1; continue

    # End of table
    if in_table and not line.startswith('|'):
        flush_table(); continue

    # Blank line → flush paragraph
    if not line:
        flush_para()
        # Check if next line starts new content (not continuation)
        i += 1; continue

    # Regular text — accumulate into paragraph buffer
    if line and not line.startswith('|') and not line.startswith('#'):
        if in_table: flush_table()
        para_buf.append(line)
        i += 1; continue
    i += 1

# Final flush
flush_para(); flush_table()
if in_code and code_buf:
    p = doc.add_paragraph(); p.paragraph_format.left_indent = Cm(1)
    run = p.add_run('\n'.join(code_buf))
    run.font.name = 'Consolas'; run.font.size = Pt(9)

out = 'D:/project/AutoResearch-rice-T2T/manuscripts/master_thesis_proposal_v2.docx'
doc.save(out)
print(f'Saved: {out} ({os.path.getsize(out)/1000:.0f} KB)')
