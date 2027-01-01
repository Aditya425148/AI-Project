"""Navigation help only. Applicability and reviewed evidence stay in rules.py."""
import re


def asks_for_documents(text):
    return bool(re.search(
        r"\b(?:documents?|docs?|paperwork|papers?|proofs?|dastave[zj]|ka+ga[zj](?:aat)?)\b|दस्तावेज|कागज",
        text, re.I
    ) and re.search(
        r"\b(?:what|which|need(?:ed)?|required?|requirements?|list|checklist|bring|submit|upload|"
        r"kaun|kon|kya|chahiye|chahie|lagenge|lagte|zaroori|batao)\b|क्या|कौन|चाहिए|\?",
        text, re.I
    ))


def document_list(agent, facts, hi):
    def tr(en, hinglish):
        return hinglish if hi else en

    if agent == "FSSAIAgent":
        title = "FSSAI · " + ("Bakery" if facts.get("activity") == "bakery" else "FoSCoS")
        items = [
            tr("For a Registration Certificate, keep an applicant photo and a government photo ID, such as a voter ID, ready.",
               "Registration Certificate ke liye applicant ki photo aur sarkari photo ID, jaise voter ID, rakhein."),
            tr("If the business address differs from the ID, also prepare proof of the business address.",
               "Business ka address ID se alag hai toh business address ka proof bhi rakhein."),
            tr("If FoSCoS shows a State or Central licence, use its separate checklist. Check premises proof and the applicant or firm's documents.",
               "Agar FoSCoS State ya Central licence dikhaye toh uski alag list dekhein. Premises proof aur applicant ya firm ke documents check karein."),
        ]
        if facts.get("preparation") != "resale":
            items.append(tr("For a manufacturing licence, prepare the production area's layout and an equipment list with capacity. These are not a general registration requirement.",
                            "Manufacturing licence ke liye production area ka layout aur machines ki capacity wali list rakhein. Ye har registration ke liye zaroori nahi hain."))
        items.append(tr("In FoSCoS, select the premises state and Kind of Business to see the exact upload list before submitting.",
                        "FoSCoS mein premises ka state aur Kind of Business chunein. Submit karne se pehle exact upload list dekhein."))
    else:
        title, *items = {
            "GSTAgent": ("GST",
                tr("Keep PAN details, photographs and applicable business constitution and signatory authorisation proofs ready.",
                   "PAN details, photos aur applicable business constitution aur signatory authorisation proof rakhein."),
                tr("For the main address, check ownership proof for owned premises or a rent agreement and landlord's ownership proof for rented premises.",
                   "Apni jagah ke liye ownership proof, rented jagah ke liye rent agreement aur owner ka ownership proof check karein.")),
            "MSMEUdyamAgent": ("Udyam",
                tr("Standard self-declaration requires no document uploads. Have Aadhaar, PAN and GSTIN if applicable ready for verification.",
                   "Standard self-declaration mein documents upload nahi karne hote. Verification ke liye Aadhaar, PAN aur lagu ho toh GSTIN rakhein."),
                tr("Keep bank, address and business activity details handy.", "Bank, address aur business activity ki details rakhein.")),
            "MunicipalAgent": ("MCD",
                tr("Confirm MCD jurisdiction and the exact trade first. Prepare premises occupancy and applicant details.",
                   "MCD area aur trade confirm karein. Jagah ke possession aur applicant ki details rakhein."),
                tr("Check the selected trade's form for address evidence and any additional clearances.", "Trade form mein address proof aur extra clearance ki list dekhein.")),
            "EnvironmentAgent": ("DPCC",
                tr("Confirm the Delhi site's category and consent type before choosing a checklist.", "Delhi site ki category aur consent type pehle confirm karein."),
                tr("Prepare a process flow diagram and wastewater and emissions details where relevant.", "Lagu ho toh process flow diagram, wastewater aur emissions details rakhein.")),
            "LabourAgent": ("EPFO",
                tr("Keep establishment PAN and registration details ready.", "Establishment PAN aur registration details rakhein."),
                tr("Prepare address, employer and workforce records. Check the employer form for required proofs.", "Address, employer aur workers ke records rakhein. Employer form mein proofs check karein.")),
            "DGFTAgent": ("DGFT · IEC",
                tr("For a new IEC, prepare firm PAN details and applicable entity and address proofs.", "Naye IEC ke liye firm ka PAN, entity aur address proof rakhein."),
                tr("Check the IEC form for accepted bank evidence, such as a cancelled cheque or bank certificate.", "IEC form mein cancelled cheque ya bank certificate jaise accepted bank proof check karein.")),
            "StartupIndiaAgent": ("DPIIT",
                tr("Prepare the incorporation or registration certificate and entity details.", "Incorporation ya registration certificate aur entity details rakhein."),
                tr("Prepare an innovation or scalability note and supporting evidence requested for your category in NSWS.", "Innovation ya scalability ka note aur NSWS category ke hisaab se supporting proof rakhein.")),
        }[agent]
    return [f"**{title} · " + tr("Document checklist", "Documents ki list") + "**",
            *[f"{i}. {item}" for i, item in enumerate(items, 1)]]


def business_example(text, activity, prior=None):
    for pattern, example in [
        ("hardware", "hardware shop"),
        ("cloth|textile|garment", "clothing shop"),
        ("electronic", "electronics shop"),
        ("grocery|kirana", "grocery shop"),
        ("furniture", "furniture shop"),
        ("stationery", "stationery shop"),
    ]:
        if activity == "retail" and re.search(pattern, text, re.I):
            return example
    return prior or activity or "business"


def attach_guides(checks, facts, example, hi, previous=()):
    for check in checks:
        if check.get("source") and check.get("status") != "inapplicable":
            check["guide"] = guide(check["agent"], facts, example, hi)
            check["guide"]["collapsed"] = check["agent"] in previous


def guide(agent, facts, example, hi):
    def tr(en, hinglish):
        return hinglish if hi else en

    def section(title, url, *steps):
        return {"title": title, "url": url, "steps": list(steps)}

    if example == "hardware shop":
        products = tr("For a hardware shop, list items such as locks and screws. List paid installation separately if offered.",
                      "Hardware shop ke liye taale aur screws jaise items likhein. Paid fitting karte hain toh use alag likhein.")
    elif facts.get("activity") == "retail":
        items = {"clothing shop": "shirts, trousers", "electronics shop": "phones, chargers",
                 "furniture shop": "tables, chairs", "stationery shop": "notebooks, pens",
                 "grocery shop": "rice, flour"}.get(example)
        products = tr(f"For your {example}, list the goods you sell", f"Apne {example} ke products likhein")
        products += (f" ({items})." if items else ".")
    else:
        products = tr(f"List the main products and paid services of your {example} separately.",
                      f"Apne {example} ke main products aur paid services alag likhein.")
    if agent == "GSTAgent":
        return section("GST · Normal taxpayer registration",
            "https://www.gst.gov.in/",
            tr("First confirm whether you need GST registration or want to register voluntarily. If unsure, pause before applying.",
               "Pehle confirm karein ki GST registration zaroori hai ya aap voluntarily karna chahte hain. Doubt ho toh abhi apply na karein."),
            tr("For a fresh application, open Services → Registration → New Registration. Choose Taxpayer, then enter your state, district, legal name as on PAN, PAN, mobile and email.",
               "Nayi application ke liye Services → Registration → New Registration kholein. Taxpayer chunein. State, district, PAN wala naam, PAN, mobile aur email bharein."),
            tr("Verify the OTPs and save the Temporary Reference Number (TRN). Use the TRN option on the same page to open Part B.",
               "OTP verify karke Temporary Reference Number (TRN) save karein. Usi page par TRN se Part B kholein."),
            tr("Complete business and owner details. Under Principal Place of Business, enter the main address and upload the proof requested for owned or rented premises.",
               "Business aur owner details bharein. Principal Place of Business mein main address aur owned ya rented jagah ke hisaab se maanga gaya proof lagayein."),
            products + tr(" Under Goods and Services, search by description and verify each HSN or service code before signing. Save the acknowledgement.",
                          " Goods and Services mein description se sahi HSN ya service code check karein. Verify karke sign karein aur acknowledgement save karein."))
    if agent == "MSMEUdyamAgent":
        return section("Udyam · Optional MSME registration",
            "https://udyamregistration.gov.in/",
            tr("Registration is free. If you already have Udyam, use Update/Cancel instead of filing again. Otherwise choose New Registration for a first-time enterprise.",
               "Registration free hai. Pehle se Udyam hai toh Update/Cancel dekhein. Pehli baar ke liye New Registration chunein."),
            tr("Verify the authorised person's Aadhaar and OTP on the portal. Confirm organisation type and PAN. Supply GSTIN if applicable.",
               "Portal par authorised person ka Aadhaar aur OTP verify karein. Organisation type aur PAN check karein. GSTIN lagu ho toh bharein."),
            tr(f"Enter the enterprise name, address and bank details. Search the NIC activity list for what your {example} actually does.",
               f"Enterprise name, address aur bank details bharein. NIC activity list mein apne {example} ka actual kaam khojein.")
            + (tr(" If you only resell goods, look under retail trade.", " Sirf samaan bechte hain toh retail trade dekhein.") if facts.get("activity") == "retail" else ""),
            tr("Review investment and turnover details. Keep estimates separate from actual sales. Check the declaration, submit and save the registration number when issued.",
               "Investment aur turnover check karein. Estimate ko actual sales mein na daalein. Declaration padhkar submit karein aur number milne par save karein."))
    if agent == "FSSAIAgent":
        return section("FoSCoS · FSSAI", "https://foscos.fssai.gov.in/",
            tr("For a new food premises, choose Apply for New License/Registration. Select the location type and state of the premises.",
               "Nayi food premises ke liye Apply for New License/Registration kholein. Jagah ka type aur state chunein."),
            tr(f"Under Kind of Business, match the work at your {example}. Compare preparation on-site with resale of finished products. Select only activities you perform.",
               f"Kind of Business mein apne {example} ka kaam milayein. Wahin banana aur ready products resell karna alag hain. Jo kaam karenge wahi chunein."),
            tr("Enter the capacity or sales details requested. Review the displayed registration or licence options and document list. Complete the matching form, check fees and save the reference after submission.",
               "Maangi gayi capacity ya sales bharein. Registration ya licence options aur documents dekhein. Sahi form bharein, fees check karein aur submit karne par reference save karein."))
    if agent == "MunicipalAgent":
        return section("MCD · Health Trade Licence", "https://etl.mcdonline.nic.in/",
            tr("Confirm the address is under MCD. If another authority covers the premises, stop here and use that authority.",
               "Address MCD ke andar hai ya nahi check karein. Doosri authority ho toh usi ka portal use karein."),
            tr("Follow the MCD Health Trade License link. Sign in or sign up and verify your mobile. Select the fresh licence service for a new application.",
               "MCD Health Trade License link kholein. Login ya sign up karke mobile verify karein. Nayi application ke liye fresh licence service chunein."),
            tr(f"Match your {example} to the trade list. Check the address, area, required documents and fee before submission. Save the receipt.",
               f"Trade list mein apna {example} milayein. Address, area, documents aur fee check karke submit karein. Receipt rakhein."))
    if agent == "LabourAgent":
        return section("EPFO · Employer services", "https://www.epfindia.gov.in/",
            tr("List employees, contract staff and any previous establishment code. Confirm EPF coverage before registering.",
               "Employees, contract staff aur purana establishment code note karein. Registration se pehle EPF coverage confirm karein."),
            tr("Open Services → For Employers. Use the establishment registration link for a new employer or employer login for an existing code.",
               "Services → For Employers kholein. Naye employer ke liye establishment registration link aur existing code ke liye employer login use karein."),
            tr("Follow the linked form for your entity type. Review employer, workforce and start-date details, verify as instructed and save the acknowledgement.",
               "Entity type ke hisaab se form kholein. Employer, workers aur start date check karein. Verification karke acknowledgement save karein."))
    if agent == "EnvironmentAgent":
        return section("DPCC · Delhi", "https://www.dpcc.delhigovt.nic.in/",
            tr("Use DPCC only for a Delhi site. List production processes, wastewater and emissions before checking the industry category.",
               "Sirf Delhi site ke liye DPCC dekhein. Industry category check karne se pehle process, wastewater aur emissions likhein."),
            tr("Find the latest industry classification and match every process. Confirm the category with DPCC if unclear. Do not assume White category.",
               "Latest industry classification mein har process milayein. Category clear na ho toh DPCC se poochhein. White category assume na karein."),
            tr("Check current notices for the applicable undertaking, consent or authorisation route. Follow the linked service only after confirming which applies and save the receipt.",
               "Latest notice mein undertaking, consent ya authorisation ka route check karein. Applicable service confirm karke link kholein aur receipt rakhein."))
    if agent == "DGFTAgent":
        return section("DGFT · Importer Exporter Code (IEC)", "https://www.dgft.gov.in/",
            tr("Check the policy reference for exemptions and service trade rules. If you already hold an IEC, use your existing profile.",
               "Policy reference mein exemptions aur services ke rules dekhein. IEC pehle se hai toh existing profile use karein."),
            tr("If a new IEC is needed, register as Importer/Exporter and sign in. Open Services → IEC Profile Management → Apply for IEC.",
               "Naya IEC chahiye toh Importer/Exporter ke roop mein register karke login karein. Services → IEC Profile Management → Apply for IEC kholein."),
            tr("Check PAN, firm name, address and bank details against your records. Upload requested proofs, review fees, sign and save the application reference.",
               "PAN, firm name, address aur bank details milayein. Proof lagayein, fees dekhein, sign karein aur application reference save karein."))
    if agent == "StartupIndiaAgent":
        return section("DPIIT · Optional startup recognition", "https://www.nsws.gov.in/",
            tr("Read the Startup India eligibility reference first. Check entity type, age, turnover, formation history and innovation criteria before applying.",
               "Pehle Startup India eligibility reference padhein. Entity type, age, turnover, formation aur innovation criteria check karein."),
            tr("If eligible, sign in to NSWS. Under Add Approvals → Central Approvals, search for Registration as a Startup and add it to the dashboard.",
               "Eligible hain toh NSWS mein login karein. Add Approvals → Central Approvals mein Registration as a Startup khojkar dashboard mein jodein."),
            tr("Open the application. Enter incorporation details, explain your innovation or growth model and attach the requested evidence. Review and save the submission reference.",
               "Application mein incorporation details aur innovation ya growth model likhein. Maange gaye proof lagayein, review karein aur submission reference rakhein."))
    raise ValueError("Missing portal guide")
