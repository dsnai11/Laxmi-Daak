"""Set each branch's branch_code from the agreed branch-code sheet.

The sheet (180 rows, code -> name) was supplied by the business. Each sheet
row is matched to an existing branch by NAME (case, spaces and brackets
ignored, so "AGAR MALWA (MP)" matches "AGAR MALWA"). Branches whose name is
not in the sheet are listed so they can be reviewed.

Dry run is the default. Nothing is saved unless --apply is given.

    venv/bin/python scripts/apply_branch_code_sheet.py           # dry run
    venv/bin/python scripts/apply_branch_code_sheet.py --apply   # save

Take a database backup first (Handover.md section 7).
"""
import re
import sys

sys.path.insert(0, '.')

from app import create_app, db
from app.config import Config
from app.models.branch import Branch

SHEET = [('ABU', 'ABU ROAD'),
 ('AMWA', 'AGAR MALWA (MP)'),
 ('ARD', 'AGRA ROAD'),
 ('AHM', 'AHMEDABAD (GUJARAT)'),
 ('AJG', 'AJEETGARH'),
 ('AJM', 'AJMER'),
 ('ALOT', 'ALOT (MP)'),
 ('AND', 'ANAND (GUJARAT)'),
 ('AST', 'ASHTA (MP)'),
 ('ASD', 'ASIND'),
 ('BGR', 'BAGRU (JAIPUR)'),
 ('BLR', 'BALOTRA'),
 ('BNS', 'BANSURE'),
 ('BRN', 'BARAN'),
 ('BRD', 'BARODA (GUJARAT)'),
 ('BSI', 'BASSI'),
 ('BWR', 'BEAWAR'),
 ('BHR', 'BEHROR (ALWAR)'),
 ('BHA', 'BHADRA'),
 ('BKT', 'BHANKROTA (JAIPUR)'),
 ('BLW', 'BHILWARA'),
 ('BNL', 'BHINMAL'),
 ('BJN', 'BIJAYNAGAR (AJMER)'),
 ('BKN', 'BIKANER'),
 ('BDL', 'BODELI (GUJARAT)'),
 ('BND', 'BUNDI'),
 ('CRW', 'CHIRAWA (JHUNJHUNU)'),
 ('CRG', 'CHITTORGARH'),
 ('CHM', 'CHOMU'),
 ('CHU', 'CHURU'),
 ('DRG', 'DANTARAMGARH'),
 ('DOS', 'DAUSA'),
 ('DGN', 'DEGANA'),
 ('DOL', 'DEOLI (TONK)'),
 ('DPL', 'DEPALPUR (MP)'),
 ('DWS', 'DEWAS (MP)'),
 ('DMN', 'DHAMNOD (MP)'),
 ('DUD', 'DUDU'),
 ('FAT', 'FATEHPUR'),
 ('GDR', 'GODHRA (GUJARAT)'),
 ('GNM', 'GOPINATH MARG (JAIPUR)'),
 ('HLL', 'HALOL (GUJARAT)'),
 ('HNG', 'HANUMANGARH'),
 ('HTN', 'HIMMATNAGAR (GUJARAT)'),
 ('IND', 'INDORE (MP)'),
 ('JPR', 'JAIPUR HO'),
 ('JLR', 'JALORE'),
 ('JLW', 'JHALAWAR'),
 ('JHO', 'JHOTWARA'),
 ('JNJ', 'JHUNJHUNU'),
 ('JBN', 'JOBNER'),
 ('JDP', 'JODHPUR'),
 ('KWT', 'KANWAT'),
 ('KPJ', 'KAPADVANJ (GUJARAT)'),
 ('KKR', 'KEKRI'),
 ('KRG', 'KHARGONE (MP)'),
 ('KSS', 'KHATUSHYAMJI'),
 ('KBM', 'KHEDBRAHMA (GUJARAT)'),
 ('KTR', 'KHETRI (JHUNJHUNU)'),
 ('REN', 'KISHANGARH RENWAL'),
 ('KGH', 'KISHANGARH-AJMER'),
 ('KOT', 'KOTA'),
 ('KOTP', 'KOTPUTLI'),
 ('KMC', 'KUCHAMAN-CITY'),
 ('LXN', 'LAXMANGARH'),
 ('LKR', 'LUNKARANSAR'),
 ('MKN', 'MAKRANA (NAGOUR)'),
 ('MAL', 'MALPURA (TONK)'),
 ('MDR', 'MANDSAUR (MP)'),
 ('MSN', 'MEHSANA (GUJARAT)'),
 ('MOD', 'MODASA (GUJARAT)'),
 ('NGR', 'NAGOUR'),
 ('NWN', 'NAWA'),
 ('NWG', 'NAWALGARH'),
 ('NKT', 'NEEM KA THANA'),
 ('NMC', 'NEEMUCH (MP)'),
 ('NWI', 'NIWAI'),
 ('NHR', 'NOHAR'),
 ('NOK', 'NOKHA'),
 ('OSN', 'OSIAN (JODHPUR)'),
 ('PLPR', 'PALANPUR (GUJARAT)'),
 ('PLI', 'PALI'),
 ('PBS', 'PARBATSAR'),
 ('PTN', 'PATAN (GUJARAT)'),
 ('PWT', 'PAWTA (KOTPUTALI)'),
 ('PLD', 'PHALODI'),
 ('PHU', 'PHULERA'),
 ('PPR', 'PIPARCITY (JODHPUR)'),
 ('RJS', 'RAJSAMAND'),
 ('RTN', 'RATANGARH (RAJ)'),
 ('RTM', 'RATLAM (MP)'),
 ('RTR', 'RAWATSAR'),
 ('RNG', 'REENGUS'),
 ('SDS', 'SARDARSAHAR (CHURU)'),
 ('SPR', 'SHAHPURA'),
 ('SNR', 'SANGANER'),
 ('SMG', 'SHAMGARH (MP)'),
 ('SDG', 'SHRI DUNGARGARH'),
 ('SJP', 'SHUJALPUR (MP)'),
 ('SKR', 'SIKAR'),
 ('SRH', 'SIROHI'),
 ('STC', 'SOJAT CITY'),
 ('SGN', 'SRI GANGANAGAR'),
 ('SJN', 'SUJANGARH (RAJ)'),
 ('SRP', 'SUMERPUR (PALI)'),
 ('ANG', 'SURATGARH (RAJ)'),
 ('SDN', 'SURENDRANAGAR (GUJARAT)'),
 ('TNG', 'TARANAGAR'),
 ('TNK', 'TONK'),
 ('UDP', 'UDAIPUR'),
 ('UPW', 'UDAIPURWATI'),
 ('UJN', 'UJJAIN (MP)'),
 ('RNR', 'RAJENDRA NAGAR (MP)'),
 ('BNR', 'BADNAWAR (MP)'),
 ('BLP', 'BILASPUR (CG )'),
 ('SHR', 'Sehore (MP)'),
 ('RPR', 'RAIPUR (CG )'),
 ('NRM', 'NARMADAPURAM (MP)'),
 ('VDHA', 'VIDISHA (MP)'),
 ('BPL', 'BHOPAL (MP)'),
 ('JNG', 'JUNAGADH ( GUJARAT )'),
 ('DMR', 'DHAMTARI (CG)'),
 ('DEED', 'DEEDWANA'),
 ('PIP', 'PIPARIYA ( MP )'),
 ('BIA', 'BIAORA ( MP )'),
 ('SND', 'SANAWAD ( MP )'),
 ('RND', 'RAJNANDGAON (CG)'),
 ('MHR', 'SATNA (MP)'),
 ('DMH', 'DAMOH  (MP)'),
 ('JBL', 'JABALPUR (MP)'),
 ('CHKT', 'CHHOTI KHATU'),
 ('RWA', 'REWA (MP)'),
 ('SAG', 'SAGAR (MP)'),
 ('KTN', 'KATNI (MP)'),
 ('TKMG', 'TIKAMGARH (MP)'),
 ('BINA', 'BINA ( MP )'),
 ('CHTP', 'CHHATARPUR (MP)'),
 ('SLB', 'SALUMBER'),
 ('PRJ', 'PRAYAGRAJ ( UP)'),
 ('KHE', 'KHEDA ( GUJARAT)'),
 ('BAV', 'BAVALA ( GUJARAT)'),
 ('BIR', 'BALASINOR ( GUJARAT)'),
 ('ADB', 'VIRAMGAM ( GUJARAT)'),
 ('BVC', 'BOTAD ( GUJARAT)'),
 ('AMI', 'AMRELI (GUJARAT)'),
 ('AKV', 'ANKLESHWAR ( GUJARAT)'),
 ('PBH', 'PRATAPGARH ( UP)'),
 ('GUNA', 'GUNA (MP)'),
 ('KMB', 'KAUSHAMBI ( UP)'),
 ('ASN', 'ASHOKNAGAR (MP)'),
 ('MZP', 'MIRZAPUR (UP)'),
 ('BSB', 'VARANASI (UP)'),
 ('MEC', 'MERTA'),
 ('JTA', 'JAITARAN'),
 ('BAN', 'BANSWARA'),
 ('RBL', 'RAEBARELI ( UP)'),
 ('GDRW', 'GADARWARA ( MP)'),
 ('NASR', 'NASRULLAGANJ ( MP)'),
 ('SGW', 'SAGWARA'),
 ('KHAT', 'KHATEGAON ( MP )'),
 ('LKO', 'LUCKNOW ( UP)'),
 ('STP', 'SITAPUR (UP)'),
 ('HRD', 'HARDOI (UP)'),
 ('MSD', 'MAHASAMUND (CG)'),
 ('KHK', 'KHIRKIYA (MP)'),
 ('KNW', 'KHANDWA (MP)'),
 ('CNB', 'Kanpur (UP)'),
 ('SLN', 'Sultanpur'),
 ('FTP', 'Fatehpur (UP)'),
 ('ARY', 'Auraiya (UP)'),
 ('GND', 'Gunda'),
 ('KAD', 'Khadi'),
 ('ORI', 'Orai'),
 ('PNS', 'Punasa'),
 ('DHL', 'Dhule'),
 ('SHP', 'Shirpur'),
 ('SLW', 'Silwani'),
 ('SNJ', 'Sironj'),
 ('CHP', 'Chopda'),
 ('SKI', 'Sakri')]


def key(s):
    s = re.sub(r'\([^)]*\)', '', (s or '').lower())
    return re.sub(r'[^a-z0-9]', '', s)


def main():
    apply_changes = '--apply' in sys.argv
    app = create_app(Config)
    with app.app_context():
        branches = Branch.query.order_by(Branch.id).all()
        by_key = {}
        for b in branches:
            by_key.setdefault(key(b.name), []).append(b)

        plan = []
        problems = []
        matched_ids = set()
        for code, name in SHEET:
            matches = by_key.get(key(name), [])
            if not matches:
                problems.append("NOT IN DATABASE: sheet code %r = %r" % (code, name))
                continue
            if len(matches) > 1:
                problems.append("AMBIGUOUS: %r matches %s -- skipped" % (
                    name, [(m.id, m.name, m.branch_code) for m in matches]))
                continue
            b = matches[0]
            matched_ids.add(b.id)
            if b.branch_code != code:
                plan.append((b, code))

        taken = {b.branch_code: b for b in branches}
        safe_plan = []
        for b, code in plan:
            holder = taken.get(code)
            if holder and holder.id != b.id and holder.id not in matched_ids:
                problems.append("CODE CLASH: %r is held by branch id %s %r, which is not in the sheet -- skipped"
                                % (code, holder.id, holder.name))
                continue
            safe_plan.append((b, code))

        print("Sheet rows: %d. Branches to change: %d." % (len(SHEET), len(safe_plan)))
        print()
        for b, code in safe_plan:
            print("  id=%-4s %-40r %r -> %r" % (b.id, b.name, b.branch_code, code))

        if problems:
            print()
            print("--- Needs review (not changed) ---")
            for p in problems:
                print("  " + p)

        not_in_sheet = [b for b in branches if b.id not in matched_ids]
        print()
        print("--- Branches in database NOT in the sheet (%d) ---" % len(not_in_sheet))
        for b in not_in_sheet:
            print("  id=%-4s code=%-12r name=%r" % (b.id, b.branch_code, b.name))

        if not apply_changes:
            print()
            print("DRY RUN ONLY -- nothing saved. Re-run with --apply.")
            return

        # Two passes: branch_code is unique, so move every changing branch to a
        # temporary code first, then to its final code. This avoids a clash
        # when one branch takes over a code another branch is giving up.
        for b, _ in safe_plan:
            b.branch_code = 'TMP%07d' % b.id
        db.session.flush()
        for b, code in safe_plan:
            b.branch_code = code
        db.session.commit()
        print()
        print("Saved: %d branch code(s) updated." % len(safe_plan))


if __name__ == '__main__':
    main()
