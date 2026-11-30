"""Share of workers with a usual workplace who work in another province.

Statistics Canada table 98-10-0459-01 (2021 Census, 25% sample: employed labour
force aged 15 and over with a usual place of work), downloaded to
data/raw/commuting/98100459-eng.zip through the Web Data Service. Residence
province from the DGUID, work province from the suffix of the workplace's name.
Small cells are randomly rounded by Statistics Canada. The census was taken in
May 2021, with many people working at home (they have no usual place of work
outside it and are not counted), so levels are lower than normal; the shares are
of those still commuting. The 2016 table (98-400-X2016325) sits behind a
security check and was not fetched.

    python3 -I data/scripts/interprovincial_commuting.py   # writes data/commuting.json
"""
import csv
import io
import json
import zipfile
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
ZIP = ROOT / "data" / "raw" / "commuting" / "98100459-eng.zip"
PR = {"10": "NL", "11": "PE", "12": "NS", "13": "NB", "24": "QC", "35": "ON", "46": "MB", "47": "SK", "48": "AB", "59": "BC"}
SUFFIX = {"N.L.": "10", "P.E.I.": "11", "N.S.": "12", "N.B.": "13", "Que.": "24", "Ont.": "35", "Man.": "46", "Sask.": "47",
          "Alta.": "48", "B.C.": "59", "Y.T.": "60", "N.W.T.": "61", "Nvt.": "62"}


def main():
    z = zipfile.ZipFile(ZIP)
    work, odd = {}, []
    for row in csv.reader(io.TextIOWrapper(z.open("98100459_MetaData.csv"), encoding="utf-8-sig")):
        if len(row) > 3 and row[0] == "2" and row[3].isdigit():
            suffix = row[1].rsplit(", ", 1)[-1]
            if suffix in SUFFIX:
                work[row[3]] = SUFFIX[suffix]
            else:
                odd.append(row[1])
    flow, pairs, unmatched = defaultdict(int), defaultdict(int), 0
    r = csv.reader(io.TextIOWrapper(z.open("98100459.csv"), encoding="utf-8-sig"))
    next(r)
    for row in r:
        if len(row) < 6:
            continue  # notes after the data
        n = row[5]
        if n in ("0", "", "x", "..", "..."):
            continue
        home, dest = row[2][9:11], work.get(row[4].split(".")[1])
        if dest is None:
            unmatched += int(n)
            continue
        flow[(home, dest)] += int(n)
        if home != dest and home in PR and dest in PR:
            pairs[(row[1], row[3])] += int(n)
    res = {h: sum(v for (a, b), v in flow.items() if a == h) for h in PR}
    out = {"source": "Statistics Canada 98-10-0459-01 (2021 Census)", "unmatched_workers": unmatched, "workplaces_without_province": odd,
           "workers": sum(res.values()), "to_another_province": {}, "work_side": {}, "largest_flows": []}
    cross = {h: sum(v for (a, b), v in flow.items() if a == h and b != h) for h in PR}
    for h, name in PR.items():
        out["to_another_province"][name] = {"workers": res[h], "cross": cross[h], "share": round(cross[h] / res[h], 4)}
        jobs = sum(v for (a, b), v in flow.items() if b == h)
        out["work_side"][name] = round(sum(v for (a, b), v in flow.items() if b == h and a != h) / jobs, 4)
    out["canada_share"] = round(sum(cross.values()) / sum(res.values()), 4)
    on_qc = flow[("35", "24")] + flow[("24", "35")]
    out["ontario_quebec_part_of_cross"] = round(on_qc / sum(cross.values()), 3)
    out["canada_share_without_ontario_quebec"] = round((sum(cross.values()) - on_qc) / sum(res.values()), 4)
    out["largest_flows"] = [[a, b, n] for (a, b), n in sorted(pairs.items(), key=lambda t: -t[1])[:8]]
    (ROOT / "data" / "commuting.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
