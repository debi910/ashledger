"""Parse plant-wise tables (Table 5.x, 'Ash Generation and Utilization Data of <State> for the FY 2025-26')
from CEA India Fly Ash Year Book 2026. Uses word positions: each data row is anchored by its numeric cells;
wrapped name/utility words are assigned to the nearest anchored row by vertical distance.
Usage: python parse_yearbook.py <yearbook.pdf> <out.csv>"""
import re, sys, csv, pdfplumber
from collections import defaultdict
NUM = re.compile(r"^\d+(\.\d+)?$")
STATES = ["Andhra Pradesh","Assam","Bihar","Chhattisgarh","Gujarat","Haryana","Jharkhand","Karnataka","Maharashtra","Madhya Pradesh","Odisha","Punjab","Rajasthan","Tamil Nadu","Telangana","Uttar Pradesh","West Bengal"]
out, totals = [], []
with pdfplumber.open(sys.argv[1]) as pdf:
    table_state = None
    for pno, page in enumerate(pdf.pages, 1):
        text = page.extract_text() or ""
        m = re.search(r"Table (5\.\d+) Ash Generation and Utilization Data of ([A-Za-z ]+?) for the FY", text)
        if m: table_state = (m.group(1), m.group(2).strip())
        elif not table_state: continue
        words = page.extract_words(keep_blank_chars=False, use_text_flow=False)
        # header x positions
        hx = {}
        for w in words:
            if w["text"] == "Plant": hx.setdefault("plant", w["x0"])
            if w["text"] == "Power" and "Utility" in text: hx.setdefault("utility", w["x0"])
            if w["text"] == "Installed": hx.setdefault("cap", w["x0"])
        if not m and "Grand" not in text and not any(s in text for s in STATES): 
            table_state = None; continue
        # group words into lines by 'top'
        lines = defaultdict(list)
        for w in words: lines[round(w["top"]/3)].append(w)
        anchors = []
        for k in sorted(lines):
            ws = sorted(lines[k], key=lambda w: w["x0"])
            toks = [w["text"] for w in ws]
            line = " ".join(toks)
            if "Grand Total" in line:
                nums = [t for t in toks if NUM.match(t)]
                if len(nums) >= 3: totals.append(dict(table=table_state[0], state=table_state[1], gen=nums[-3], util=nums[-2], pct=nums[-1]))
                continue
            st = next((s for s in STATES if s in line), None)
            nums_right = [w for w in ws if NUM.match(w["text"])]
            if st and len(nums_right) >= 4:
                gen, util, pct = [w["text"] for w in nums_right[-3:]]
                cap = nums_right[-4]["text"]
                y = sum(w["top"] for w in ws)/len(ws)
                sno = toks[0] if toks[0].isdigit() and ws[0]["x0"] < hx.get("plant", 100) else ""
                anchors.append(dict(y=y, sno=sno, cap=cap, gen=gen, util=util, pct=pct, state=st, name=[], utility=[], capx=nums_right[-4]["x0"]))
        if not anchors: continue
        capx = min(a["capx"] for a in anchors)
        ux = hx.get("utility", None)
        for k in sorted(lines):
            for w in lines[k]:
                if w["x0"] >= capx - 2 or NUM.match(w["text"]) and w["x0"] < hx.get("plant", 80): continue
                if w["top"] < min(a["y"] for a in anchors) - 40 or w["top"] > max(a["y"] for a in anchors) + 40: continue
                if w["text"] in ("Plant","Name","Power","Utility","S.","No.","Installed","Capacity","(MW)"): continue
                a = min(anchors, key=lambda a: abs(a["y"] - w["top"]))
                if abs(a["y"] - w["top"]) > 30: continue
                (a["utility"] if ux and w["x0"] >= ux - 3 else a["name"]).append((w["top"], w["x0"], w["text"]))
        for a in anchors:
            j = lambda L: re.sub(r"- (?=[A-Z])", "", " ".join(t for _,_,t in sorted(L))).strip()
            out.append(dict(table=table_state[0], sno=a["sno"], plant=j(a["name"]), utility=j(a["utility"]), capacity_mw=a["cap"], state=a["state"], ash_gen_lmt=a["gen"], ash_util_lmt=a["util"], util_pct=a["pct"], page=pno))
with open(sys.argv[2], "w", newline="") as f:
    wr = csv.DictWriter(f, fieldnames=list(out[0].keys())); wr.writeheader(); wr.writerows(out)
with open(sys.argv[2].replace(".csv", "_totals.csv"), "w", newline="") as f:
    wr = csv.DictWriter(f, fieldnames=list(totals[0].keys())); wr.writeheader(); wr.writerows(totals)
print(f"plants={len(out)} state_totals={len(totals)}")
