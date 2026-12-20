#!/usr/bin/env python3
"""Build a source-linked, offline cloud-provider comparison.

The hand-transcribed series refer to physical PDF pages. Existing Microsoft
facility rows are read from the Microsoft Table 15 transcription.
"""
import argparse
import csv
import shutil
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/processed/cloud_comparison"
TEMPLATES = ROOT / "data/templates"
DOCS = ("AMZ_SUST_2025", "MSFT_DATA_2026", "MSFT_ESR_2026", "GOOGL_ENV_2026")
AMZ, MS, MSN, GOOG = DOCS


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


REG = {row["document_id"]: row for row in read(ROOT / "data/documents.csv")}
OBS, COM, DISC = [], [], []
FACTORS = {
    ("MWh", "MWh"): "1", ("MMT CO2e", "tCO2e"): "1000000",
    ("mt CO2e", "tCO2e"): "1", ("tCO2e", "tCO2e"): "1",
    ("%", "%"): "1", ("ML", "m3"): "1000",
    ("billion liters", "m3"): "1000000", ("PUE", "ratio"): "1",
    ("L/kWh", "L/kWh"): "1", ("L per kWh", "L/kWh"): "1", ("ratio", "ratio"): "1",
}


def source(doc, page, section):
    r = REG[doc]
    return dict(company=r["company"], company_group=r["company_group"],
                document_id=doc, document_title=r["document_title"],
                source_url=r["source_url"], local_filename=r["local_filename"],
                pdf_page=str(page), printed_page=str(page),
                source_location=f"PDF p. {page}, {section}")


def period_dates(period, doc):
    year = int(period[-4:])
    if doc in (MS, MSN):
        return f"{year-1}-07-01", f"{year}-06-30"
    return f"{year}-01-01", f"{year}-12-31"


def observe(doc, page, section, code, name, value, unit, canonical, period,
            asset, method, *, geography="Global", scope="", assurance="not_stated",
            notes=""):
    start, end = period_dates(period, doc)
    normal = ""
    if unit and canonical:
        normal = format(Decimal(str(value)) * Decimal(FACTORS[(unit, canonical)]), "f")
    row = dict(observation_id=f"OBS_CLOUD_{len(OBS)+1:06d}", **source(doc, page, section),
               metric_code=code, metric_name_as_reported=name, reported_value=str(value),
               reported_unit=unit, normalized_value=normal,
               normalized_unit=canonical if normal else "", reporting_period_label=period,
               period_start=start, period_end=end, publication_date=REG[doc]["publication_date"],
               geographic_scope=geography,
               organisational_boundary="Company-wide" if asset == "All operations" else "Data-centre business",
               asset_boundary=asset, scope_or_category=scope,
               methodology_definition=method, assurance_status=assurance,
               table_or_figure=section,
               evidence_excerpt=f"{name}; {period}: {value} {unit}".strip(),
               extraction_method="other", extraction_confidence="medium",
               manual_verification_status="needs_review",
               comparability_notes=notes)
    OBS.append(row)


def series(doc, page, section, code, name, values, unit, canonical, method,
           *, asset="All operations", scope="", notes="", assured_2025=False):
    for year, value in zip((2023, 2024, 2025), values):
        period = ("FY" if doc in (MS, GOOG) else "CY") + str(year)
        assurance = "limited_assurance" if assured_2025 and year == 2025 else "not_stated"
        observe(doc, page, section, code, name, value, unit, canonical, period,
                asset, method, scope=scope, assurance=assurance, notes=notes)


def amazon():
    method = "Amazon-wide carbon footprint; the table includes environmental attribute certificate adjustments for specified scopes. See p. 46."
    for code, label, vals, scope in [
        ("ghg_scope1", "Emissions from Direct Operations (Scope 1)", ["14.22","15.13","15.37"], "Scope 1"),
        ("ghg_scope2_basis_unspecified", "Emissions from Purchased Electricity (Scope 2)", ["2.76","2.80","3.74"], "Scope 2; basis unspecified"),
        ("ghg_scope3_total", "Emissions from Indirect Sources (Scope 3)", ["48.30","51.62","61.74"], "Scope 3 total"),
    ]:
        series(AMZ,46,"Amazon's Carbon Footprint",code,label,vals,"MMT CO2e","tCO2e",
               method,scope=scope,notes="Corporate inventory includes non-AWS activities. Scope 2 basis is unspecified in this table." if "Scope 2" in scope else "Corporate inventory; not AWS-only. Values are rounded in the source.")
    observe(AMZ,10,"Scaling Carbon-Free Energy","renewable_electricity_share",
            "Electricity consumption matched with renewable energy","100","%","%","CY2025",
            "All operations","Annual matching with renewable energy projects and renewable grid mix; see p. 50.",
            notes="Annual matching differs from hourly carbon-free energy.")
    observe(AMZ,10,"Emissions from Purchased Electricity","pue","Global data center PUE",
            "1.14","","","CY2025","Data centres",
            "Global data-center PUE; definition on p. 50. The number is a ratio.",
            notes="No unit is printed beside the number. Value is retained without normalization.")
    for year, val in zip((2023,2024,2025),("0.18","0.15","0.12")):
        observe(AMZ,15,"Water Use Effectiveness in Amazon Data Centers","wue",
                "Water Use Effectiveness",val,"L/kWh","L/kWh",f"CY{year}","Data centres",
                "Litres withdrawn per kWh of IT load on average, as defined on p. 14.",
                notes="Global data-centre WUE; compare definitions before using across providers.")
    observe(AMZ,14,"Water Positive Data Centers","water_withdrawal",
            "Global data center water withdrawal","9.4","billion liters","m3","CY2025",
            "Data centres","Global leased, owned and shared data centers withdrew 9.4 billion litres.",
            notes="Rounded value; converted at 1 billion litres = 1 million m3. Not company-wide consumption.")


def microsoft():
    method = "Operational-control corporate inventory; GHG Protocol Table 1A. Scope 3 is rounded to the nearest thousand. See pp. 9-11."
    specs = [
        ("ghg_scope1","Scope 1",[144960,143510,170887],"Scope 1"),
        ("ghg_scope2_location_based","Scope 2 Location-based",[8077403,9955368,12030556],"Scope 2 location-based"),
        ("ghg_scope2_market_based","Scope 2 Market-based",[393134,259090,2707428],"Scope 2 market-based"),
        ("ghg_scope3_total","Subtotal emissions (Scope 3)",[17123000,16290000,18243000],"Scope 3 total"),
    ]
    for code, name, vals, scope in specs:
        series(MS,3,"Table 1A",code,name,vals,"mt CO2e","tCO2e",method,scope=scope,assured_2025=True,
               notes="Table 1A uses GHG Protocol accounting. FY2025 specified information has limited assurance; earlier years are outside that review.")
    specs = [
        (6,"Table 5","total_energy_consumption","Total energy consumption",[24007868,30207220,37461476],"MWh","MWh","Includes fuel, electricity, cooling, hot water and steam."),
        (6,"Table 5","electricity_consumption_total","Electricity",[23567502,29829540,37026353],"MWh","MWh","Electricity component of energy consumption within the organization."),
        (6,"Table 5","renewable_electricity_consumption","Total matched renewable electricity",[23567502,29829540,34534392],"MWh","MWh","Matched electricity for renewable targets or Scope 2 accounting; excludes grid mix and Scope 3 procurement."),
        (6,"Table 6","renewable_electricity_share","Percentage of direct renewable electricity",[59,78,100],"%","%","Direct renewable share includes renewable grid mix and specified contractual sources."),
        (7,"Table 8","water_withdrawal","Total water withdrawals",[9666,11590,13266],"ML","m3","Operational-control water inventory; prior years recalculated."),
        (7,"Table 8","water_consumption","Total water consumption",[5818,6693,8170],"ML","m3","Operational-control water inventory; prior years recalculated."),
        (7,"Table 8","water_discharge","Total water discharges",[3848,4897,5096],"ML","m3","Operational-control water inventory; prior years recalculated."),
    ]
    for page, section, code, name, vals, unit, canon, method in specs:
        series(MS,page,section,code,name,vals,unit,canon,method,assured_2025=True,
               notes="Global enterprise operational control. FY2025 specified information has limited assurance; historical figures are outside that review.")
    observe(MSN,24,"Datacenters: Improving water and energy efficiency","wue",
            "Global average WUE","0.27","L/kWh","L/kWh","FY2025","Data centres",
            "Owned datacenters; WUE is yearly datacenter water use for cooling and humidification divided by energy use. See note 12 on p. 64.",
            notes="Narrative report figure. Denominator is described as energy use; confirm equivalence with other providers' IT-load definitions.")
    # The Table 15 transcription is checked against the PDF by audit_cloud_evidence.
    # Retain site-level boundaries and its outside-assurance caveat.
    for original in read(ROOT / "data/transcriptions/microsoft_datacenter_locations.csv"):
        if original["document_id"] != MS or original["pdf_page"] != "25" or original["metric_code"] not in ("electricity_consumption_data_centres","water_withdrawal"):
            continue
        row = dict(original)
        row["observation_id"] = f"OBS_CLOUD_{len(OBS)+1:06d}"
        row["extraction_method"] = "other"
        OBS.append(row)


def google():
    ghg = "GHG Protocol operational-control inventory for Alphabet and subsidiaries; see p. 82. Scope 3 is GHGP-aligned, before ambition-based exclusions."
    for code, name, vals, scope in [
        ("ghg_scope1","Scope 1",[75100,71700,86100],"Scope 1"),
        ("ghg_scope2_location_based","Scope 2 (location-based)",[9085700,11067100,15148700],"Scope 2 location-based"),
        ("ghg_scope2_market_based","Scope 2 (market-based)",[3288000,2898600,2815000],"Scope 2 market-based"),
        ("ghg_scope3_total","Total scope 3 GHGP-aligned",[11557000,12967000,15946000],"Scope 3 GHGP-aligned"),
    ]:
        series(GOOG,90,"Environmental metrics data tables: GHG emissions",code,name,vals,
               "tCO2e","tCO2e",ghg,scope=scope,assured_2025=True,
               notes="2025 marked for limited assurance in the table; prior years may have been recalculated. Ambition-based Scope 3 is a different series.")
    energy = "Energy and electricity for the report's operational boundary; methods on pp. 86-87. Renewable matching includes grid renewables."
    for code, name, vals, unit, canon in [
        ("total_energy_consumption","Total energy consumption",[25597500,32262400,44046500],"MWh","MWh"),
        ("electricity_consumption_total","Total electricity consumption",[24994000,31713900,43586600],"MWh","MWh"),
        ("renewable_electricity_consumption","Total electricity procured from renewable sources",[24994000,31713900,43586600],"MWh","MWh"),
        ("renewable_electricity_share","Electricity procured from renewable sources",[100,100,100],"%","%"),
    ]:
        series(GOOG,93,"Energy and global renewable energy match",code,name,vals,unit,canon,
               energy,assured_2025=True,notes="Annual renewable matching is different from hourly carbon-free energy.")
    series(GOOG,93,"Electricity consumption","electricity_consumption_data_centres",
           "Data centers",[23980800,30637100,42415800],"MWh","MWh",
           "Data-center electricity component of total electricity consumption; see pp. 86-87.",
           asset="Data centres",assured_2025=True,notes="Google data centers, including non-cloud workloads.")
    series(GOOG,95,"Data center energy efficiency (PUE)","pue",
           "Average annual fleet-wide PUE across Google-owned and -operated data center campuses",
           ["1.10","1.09","1.09"],"PUE","ratio",
           "Annual fleet-wide PUE for owned and operated campuses.",asset="Data centres",
           notes="PUE is dimensionless. Table labels the unit PUE.")
    for code, name, vals in [
        ("water_withdrawal","Water withdrawal",[8653,11011,14689]),
        ("water_consumption","Water consumption",[6352,8135,10869]),
        ("water_discharge","Water discharge",[2301,2876,3820]),
    ]:
        series(GOOG,96,"Global operational water use",code,name,vals,"Million gallons","",
               "Owned and fully leased data centers and owned and leased offices and other assets. Consumption is withdrawal less discharge; estimates may be used. See p. 87.",
               assured_2025=True,notes="Gallons are reported without an explicit gallon convention in the table; no conversion applied.")
    for code, name, value in [
        ("water_withdrawal","Data centers water withdrawal",13562),
        ("water_consumption","Data centers water consumption",10523),
        ("water_discharge","Data centers water discharge",3039),
    ]:
        observe(GOOG,96,"Water use by data centers and offices",code,name,value,"Million gallons","",
                "FY2025","Data centres","Data-center component of global operational water use. See p. 87.",
                assurance="limited_assurance",notes="No gallon conversion applied; data centers include non-cloud workloads.")


def commit(doc, page, section, category, kind, text, year, boundary, evidence,
           *, metric="", value="", unit="", direction="", baseline="", progress="",
           pv="", pu="", pp="", geography="Global"):
    COM.append(dict(commitment_id=f"COM_CLOUD_{len(COM)+1:06d}", **source(doc,page,section),
                    commitment_category=category,commitment_type=kind,commitment_text=text,
                    target_metric_code=metric,target_value=value,target_unit=unit,
                    target_direction=direction,baseline_year=baseline,target_year=year,
                    target_boundary=boundary,target_geography=geography,progress_value=pv,
                    progress_unit=pu,progress_year_or_period=pp,progress_text=progress,
                    researcher_assessment="not_assessed",table_or_section=section,
                    evidence_excerpt=evidence,manual_verification_status="needs_review",
                    comparability_notes="Company-reported ambition; independent review pending."))


def commitments():
    commit(AMZ,7,"Climate and Energy","climate","qualitative_commitment",
           "Reach net-zero carbon emissions across global operations by 2040.","2040","Global operations",
           "Climate and Energy: net-zero carbon emissions across global operations by 2040.",
           direction="net_zero_or_neutrality")
    commit(AMZ,14,"Water Positive Data Centers","water","qualitative_commitment",
           "Be water positive across global direct data-center operations by 2030.","2030",
           "Global direct data-center operations","Water Positive Data Centers: 75% of goal by end of 2025.",
           direction="increase",progress="75% of goal in 2025; 53% in 2024. Formula on p. 50.",
           pv="75",pu="%",pp="CY2025")
    commit(MS,9,"1.8 Information on metrics","climate","qualitative_commitment",
           "Become carbon negative by 2030.","2030","Scope 1, 2 market-based and Scope 3 using management criteria",
           "Section 1.8: carbon negative by 2030.",direction="net_zero_or_neutrality",baseline="2020")
    commit(MS,9,"1.8 Information on metrics","climate","quantitative_target",
           "Reduce Scope 3 emissions by more than half by 2030.","2030","Scope 3, management criteria",
           "Section 1.8: reducing Scope 3 emissions by more than half.",
           metric="ghg_scope3_total",direction="decrease",baseline="2020",
           progress="Threshold is more than 50%; exact target value is not specified here.")
    commit(MS,10,"Renewable energy and carbon removal","renewable_electricity","quantitative_target",
           "Reach 100% direct renewable electricity by 2025.","2025","Direct renewable electricity",
           "Section 1.9: 2025 100% direct renewable electricity target; Table 6 p. 6.",
           metric="renewable_electricity_share",value="100",unit="%",direction="increase",
           progress="Table 6 reports 100% direct renewable electricity in FY2025.",pv="100",pu="%",pp="FY2025")
    commit(MSN,8,"Sustainability strategy","water","qualitative_commitment",
           "Become water positive by 2030.","2030","Microsoft operations",
           "Strategy: replenishing more than we withdraw and expanding access to water and sanitation.",
           direction="increase")
    commit(MSN,24,"Datacenters","water","quantitative_target",
           "Reduce owned-datacenter WUE by 40% from the 2022 baseline by 2030.","2030",
           "Microsoft-owned datacenters","FY25 global average WUE of 0.27 L/kWh; 25% reduction since 2022.",
           metric="wue",value="40",unit="%",direction="decrease",baseline="2022",
           progress="25% reduction in WUE since 2022.",pv="25",pu="%",pp="FY2025")
    commit(GOOG,74,"Climate ambitions","climate","qualitative_commitment",
           "Reach net-zero emissions across operations and value chain by 2030.","2030",
           "Operations and value chain","Climate ambitions: net-zero emissions by 2030.",
           direction="net_zero_or_neutrality",
           progress="Ambition-based total was 14.5 million tCO2e in 2025, 81% above 2019; see p. 74.",pp="FY2025")
    commit(GOOG,74,"Climate ambitions","climate","quantitative_target",
           "Reduce absolute combined Scope 1, Scope 2 market-based and Scope 3 emissions by 50% from 2019.",
           "","Combined Scope 1, 2 market-based and 3, using the ambition boundary",
           "Climate ambitions: reduce over time by 50% from a 2019 base year.",
           value="50",unit="%",direction="decrease",baseline="2019")
    commit(GOOG,72,"Carbon-free energy ambition","other","qualitative_commitment",
           "Run on 24/7 carbon-free energy on every grid where Google operates by 2030.","2030",
           "Every grid where Google operates","Carbon-free energy ambition: 24/7 by 2030.",
           direction="increase",progress="Data centers averaged 65% hourly CFE in 2025; see p. 94. This is a partial view of the target.",
           pv="65",pu="%",pp="FY2025")
    commit(GOOG,78,"Water replenishment","water","quantitative_target",
           "Replenish 120% of freshwater consumed on average across offices and data centers by 2030.",
           "2030","Offices and Google-owned and operated data centers",
           "Water replenishment: 120% by 2030; 78% in 2025.",value="120",unit="%",
           direction="increase",progress="Estimated 78% of freshwater consumption replenished in 2025.",
           pv="78",pu="%",pp="FY2025")


CORE = ("electricity_consumption_total","electricity_consumption_data_centres",
        "total_energy_consumption","renewable_electricity_share","ghg_scope1",
        "ghg_scope2_location_based","ghg_scope2_market_based","ghg_scope2_basis_unspecified",
        "ghg_scope3_total","water_withdrawal","water_consumption","pue","wue")


def assessments():
    # A positive observation supports a bounded assessment. An absent row cannot
    # establish non-disclosure, so it remains incomplete until corpus review.
    for doc in (AMZ, MS, GOOG):
        for code in CORE:
            doc_ids = (MS, MSN) if doc == MS else (doc,)
            rows = [r for r in OBS if r["document_id"] in doc_ids and r["metric_code"] == code
                    and r["reporting_period_label"].endswith("2025")]
            pages = sorted({(r["document_id"], int(r["pdf_page"])) for r in rows})
            if rows:
                score = "3"
                if code in ("pue","wue","ghg_scope2_basis_unspecified") or (
                        doc == AMZ and code in ("ghg_scope1","ghg_scope3_total","water_withdrawal")) or any(
                        r["asset_boundary"] == "Data centres" and doc == MS for r in rows):
                    score = "2"
                rationale = ("Quantified with period, boundary and a source method." if score == "3"
                             else "Quantified, with a definition, accounting basis, unit or coverage limitation.")
                status, quantitative = "complete", "yes"
            else:
                score, status, quantitative = "", "incomplete", "unknown"
                rationale = "No matching observation in the selected extraction. Full-scope absence has not been established."
            REGROW = REG[doc]
            DISC.append(dict(assessment_id=f"DISC_CLOUD_{len(DISC)+1:06d}",
                             company=REGROW["company"],company_group=REGROW["company_group"],
                             reporting_period_label="CY2025" if doc == AMZ else "FY2025",
                             metric_code=code,reviewed_document_ids=";".join(doc_ids),
                             assessment_status=status,disclosure_score=score,
                             quantitative_disclosure=quantitative,
                             period_clarity="clear" if rows else "unknown",
                             boundary_clarity="clear" if rows else "unknown",
                             methodology_clarity=("clear" if score == "3" else "partial") if rows else "unknown",
                             evidence_pages_or_sections="; ".join(f"{d} PDF p. {p}" for d,p in pages),
                             assessment_rationale=rationale,assessor_initials="Codex",
                             comparability_notes="Assessment covers the named source and observed boundaries. Scores are provisional and measure disclosure only."))


def write(name, rows):
    fields = list(read_header(TEMPLATES / f"{name}.csv"))
    with (OUT / f"{name}.csv").open("w",encoding="utf-8",newline="") as stream:
        writer = csv.DictWriter(stream,fieldnames=fields,extrasaction="raise")
        writer.writeheader()
        writer.writerows(rows)


def read_header(path):
    with path.open(encoding="utf-8-sig",newline="") as stream:
        return next(csv.reader(stream))


def main():
    OBS.clear()
    COM.clear()
    DISC.clear()
    amazon()
    microsoft()
    google()
    commitments()
    assessments()
    OUT.mkdir(parents=True,exist_ok=True)
    for name, rows in (("environmental_observations",OBS),
                       ("environmental_commitments",COM),("disclosure_assessments",DISC)):
        write(name,rows)
        print(f"{name}: {len(rows)} rows")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replace", action="store_true", help="Back up existing outputs before rebuilding")
    args = parser.parse_args()
    if OUT.exists() and any(OUT.iterdir()):
        if not args.replace:
            parser.error("Output exists. Use --replace to back it up and rebuild.")
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        backup = ROOT / "data/backups" / ("cloud_comparison_" + stamp)
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(OUT, backup)
        print(f"Previous outputs backed up to {backup}")
    main()
