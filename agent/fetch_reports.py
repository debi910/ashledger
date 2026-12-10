"""Download a small set of published fly ash utilisation reports (public disclosures that the 2021 ash
notification requires plants to post). Polite: one request every 3 s, identifies itself, skips files already
downloaded, collects no personal data. PDFs are not committed (.gitignore).
Usage: python agent/fetch_reports.py   -> data/reports/*.pdf
"""
import pathlib, time, urllib.parse, urllib.request

REPORTS = {  # file name: source URL (found by web search, Dec 2026)
    'mahagenco_FY2025-26.pdf': 'https://www.mahagenco.in/uploade/HO_Ash Gen. & Uti. Report _FY_2025-26_2026042915292754.pdf',
    'lpgcl_lalitpur_FY2025-26.pdf': 'https://www.bajajenergy.com/bajajenergy_assets/s3fs-public/documents/LPGCL%20Flyash%20FY%202025-26.pdf',
    'tatapower_mundra_2026-02.pdf': 'https://www.tatapower.com/sustainability/environmental-compliance/tata-power,-mundra/MTPS%20Ash%20Feb%202026.pdf',
    'tatapower_mundra_2026-10.pdf': 'https://www.tatapower.com/sustainability/environmental-compliance/tata-power,-mundra/MTPS%20ASH%20October%202026.pdf',
    'maithon_2026-09.pdf': 'https://www.tatapower.com/sustainability/environmental-compliance/maithon-power-limited---maithon-project/MPL%20Ash%20September%202026.pdf',
    'ppgcl_prayagraj_2026-10.pdf': 'https://www.tatapower.com/sustainability/environmental-compliance/ims-certificate/PPGCL%20Ash%20October%202026.pdf',
    'hpgcl_2026-05.pdf': 'https://hpgcl.org.in/uploads/fileupload/WEBSITE_UPOADING_DATA_May_26.pdf',
    'mahagenco_2026-02.pdf': 'https://www.mahagenco.in/uploade/Monthly Ash report Feb. - 2026_merged_2026031111534953.pdf',
    'tatasteel_2026-03.pdf': 'https://www.tatasteel.com/media/25972/ash-generation-and-utilization-details-march26.pdf',
}

def main():
    out = pathlib.Path(__file__).resolve().parents[1] / 'data/reports'
    out.mkdir(parents=True, exist_ok=True)
    for name, url in REPORTS.items():
        dest = out / name
        if dest.exists():
            continue
        url = urllib.parse.quote(url, safe=':/%,&()-._~')
        req = urllib.request.Request(url, headers={'User-Agent': 'AshLedger research (student hackathon; public disclosures only)'})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                dest.write_bytes(r.read())
            print('ok  ', name, dest.stat().st_size, 'bytes')
        except Exception as e:
            print('FAIL', name, e)
        time.sleep(3)

if __name__ == '__main__':
    main()
