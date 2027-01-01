"""Local business planning and contextual follow-ups. No filing decisions."""
import re

BUSINESS_TOPICS = {"cost", "pricing", "stock", "customers", "online", "expand"}


def continuation(topic, question, hi):
    """Explain a recommendation or turn it into a concrete task."""
    reasons = {
        "cost": ("A break-even check shows whether realistic sales can cover fixed costs before you spend money.",
                 "Break-even check se kharch se pehle pata chalta hai ki realistic sales se fixed costs cover honge ya nahi."),
        "pricing": ("A product can sell well and still lose money after packing, delivery and fees.",
                    "Achhi sales ke baad bhi packing, delivery aur fees se loss ho sakta hai."),
        "stock": ("A reorder point protects you from running out while limiting cash tied up in unsold items.",
                  "Reorder point se stock khatam hone aur extra stock mein paisa phasne ka risk kam hota hai."),
        "customers": ("Counting paid orders tells you which promotion brings buyers instead of just views.",
                      "Paid orders ginne se pata chalega kis promotion se actual buyers aaye."),
        "online": ("Delivery costs, returns and commissions can make the same product profitable on one channel and unprofitable on another.",
                   "Delivery, returns aur commission ke kaaran wahi product ek channel par profitable aur doosre par loss mein ho sakta hai."),
        "expand": ("Sales moving from your old shop can look like growth even when total profit falls. Measure additional orders against the extra cost.",
                   "Purani shop ki sales nayi branch mein shift ho sakti hain. Naye orders ko extra kharche se compare karein."),
    }
    tasks = {
        "cost": ("Make a sheet with columns for item, one-time cost and monthly cost. Add rent, deposit, equipment and wages. Total each cost column separately.",
                 "Item, one-time cost aur monthly cost ke columns banayein. Rent, deposit, machines aur salary likhkar dono cost columns alag jodein."),
        "pricing": ("Pick one product. Write its purchase price, packing and selling fees on one line. Subtract their total from the selling price to see what remains.",
                    "Ek product ka purchase price, packing aur fees jodein. Selling price se total ghata kar bachi rakam dekhein."),
        "stock": ("For example, selling 5 units daily with a 4-day delivery time and 5 spare units gives a reorder point of 25 units.",
                  "Roz 5 units, delivery mein 4 din aur 5 extra units ka example lein. 25 units bachein toh reorder karein."),
        "customers": ("Give each promotion a different order code. Log the code, sale value and cost of every order. Compare totals at the end of the week.",
                      "Har promotion ka alag code banayein. Order ka code, sale aur cost likhein. Hafte ke end mein totals compare karein."),
        "online": ("List one product on a trial channel. Place a test order, check the invoice, measure delivery time and calculate the payout after fees.",
                   "Ek product list karein. Test order dekar invoice, delivery time aur fees ke baad payout check karein."),
        "expand": ("Create two columns for the current and proposed site. Record rent, wages and expected new orders. Try a low-demand case before deciding.",
                   "Current aur proposed site ke do columns banayein. Rent, salary aur expected naye orders likhein. Kam demand ka case bhi compare karein."),
    }
    return (reasons if question == "why" else tasks)[topic][int(hi)]


def intent(text):
    t = text.casefold().strip()
    if re.search(r"\b(pending|unfinished|remind|audit|translate|draft|notice|reconciliation)\b", t):
        return None
    for topic, pattern in (
        ("fees", r"fees?|charges?|processing time|how long|kitne din|timeline"),
        ("approvals", r"fire noc|fire safety|shops? and establishment\w*|local permissions?|local permits?|trade licen[cs]e|state approvals?|municipal permits?"),
        ("plan", r"where (?:do|should) i start|what all|next steps"),
        ("cost", r"budget|startup cost|set.?up cost|kitna (?:paisa|kharcha)|how much (?:money|investment)|cost to (?:open|start)"),
        ("pricing", r"pricing|set (?:my |the )?prices?|profit margin|selling price|daam|price kaise"),
        ("stock", r"inventory|stock|supplier|wholesaler|maal kaha"),
        ("customers", r"marketing|promote|advertis\w*|more customers|increase (?:my )?sales|customers? kaise|sales badha\w*"),
        ("online", r"sell online|online sales|marketplace|own website|online bech\w*"),
        ("expand", r"expand\w*|expansion|grow (?:my |the )?business|scale up|business badha\w*"),
        ("why", r"why|kyu|kyun|kyon|kis liye|what is the purpose|benefits? of|necessary|compulsory|mandatory|zaroori|jaruri|explain|what is (?:gst|udyam|fssai|iec)"),
        ("how", r"how|kaise|procedure|process|steps?|guide me|walk me through|where (?:do|can)|apply for"),
        ("plan", r"what (?:can|should|could|do|would|are|is)|what next|next steps?|options|roadmap|business plan|kya (?:kar|kr)\w*|kahan se|kaha se|suggest\w*|advice|recommend\w*|ab kya|what now"),
    ):
        if re.search(rf"\b(?:{pattern})\b", t):
            return topic
    return None


def portal_reason(agent, hi):
    reasons = {
        "FSSAIAgent": ("FSSAI", "The food activity at each site determines which food safety route to check. A production kitchen and a resale counter can need different information.",
                       "Har jagah ka food activity dekhkar registration ya licence check hota hai. Kitchen aur resale counter ki details alag ho sakti hain."),
        "GSTAgent": ("GST", "Check whether your sales create a tax registration obligation before filing. What you sell, where you sell and your turnover matter. A shop name alone cannot settle this.",
                     "Apply karne se pehle GST ki zaroorat check karein. Samaan ya service, sales ki jagah aur turnover matter karte hain. Sirf shop ka naam kaafi nahi hai."),
        "MSMEUdyamAgent": ("Udyam", "This optional registration identifies your enterprise as an MSME. Check whether a scheme or lender you plan to use asks for it. Benefits are not automatic.",
                           "Ye optional MSME pehchan hai. Jis scheme ya lender ko use karna hai uski conditions dekhein. Benefit ki guarantee nahi hai."),
        "MunicipalAgent": ("MCD", "This checks the local health trade requirements for the premises. Confirm the municipal boundary before applying.",
                           "Ye local health trade ke liye hai. Pehle address ki municipal boundary verify karein."),
        "LabourAgent": ("EPFO", "Review employee provident fund coverage using workforce records and any earlier coverage before creating another employer account.",
                        "Naya employer account banane se pehle staff records aur purani EPF coverage dekhein."),
        "EnvironmentAgent": ("DPCC", "The site's process and waste determine which Delhi pollution control route to verify. Check the classification before buying machinery.",
                             "Process aur waste se Delhi pollution control ka route tay hota hai. Machine lene se pehle category verify karein."),
        "DGFTAgent": ("DGFT", "An IEC identifies an importer or exporter. Check the goods or services and exemptions before applying.",
                      "IEC importer ya exporter ki pehchan hai. Apply karne se pehle goods, services aur exemptions check karein."),
        "StartupIndiaAgent": ("DPIIT", "Recognition is optional. Check entity and innovation criteria if you want to pursue startup benefits.",
                              "Recognition optional hai. Startup benefits ke liye entity aur innovation criteria check karein."),
    }
    name, en, hindi = reasons[agent]
    return f"**{name}**  {hindi if hi else en}"


def advice(topic, stage, example, city, hi, expansion, branch):
    """Concrete next actions, with a reason and a way to evaluate each option."""
    def tr(en, hindi):
        return hindi if hi else en

    place = f" ({city.title()})" if city else ""
    label = f"{example}{place}"
    if topic == "cost":
        return [
            tr(f"**Build a budget for your {label}**", f"**{label} ka budget**"),
            tr("1. Get local quotes for the deposit, setup, equipment and opening stock. Separate refundable deposits from expenses.",
               "1. Deposit, setup, machines aur starting stock ke local quotes lein. Refundable deposit alag rakhein."),
            tr("2. Add monthly rent, salaries and utilities. Estimate what you keep from each sale after materials, packaging and delivery.",
               "2. Mahine ka rent, salary aur bills jodein. Har sale se material, packing aur delivery ghata kar bachi rakam dekhein."),
            tr("3. Divide monthly fixed costs by that amount per sale to estimate break-even orders. For example, ₹30,000 ÷ ₹100 means 300 orders a month. Test a slow month before committing.",
               "3. Monthly fixed cost ko har order ki bachi rakam se divide karein. Jaise ₹30,000 ÷ ₹100 matlab 300 orders per month. Kam sales ka case bhi dekhein."),
        ]
    if topic == "pricing":
        return [
            tr("1. Add purchase or material cost, labour, wastage, packaging and per-sale fees for one item.",
               "1. Ek item ka purchase ya material cost, labour, wastage, packing aur selling fees jodein."),
            tr("2. For a target margin on the selling price, divide cost by one minus the margin. Example before tax: ₹80 ÷ 0.80 = ₹100 for a 20% margin.",
               "2. Selling price par 20% margin ke example mein ₹80 cost ko 0.80 se divide karein. Tax se pehle price ₹100 hoga."),
            tr("3. Compare with nearby sellers and test a small batch. Check whether the amount left across all sales covers rent and other fixed costs.",
               "3. Paas ki shops se compare karke chhota batch test karein. Dekhein total bachi rakam se rent aur fixed costs cover hote hain ya nahi."),
        ]
    if topic == "stock":
        return [
            tr(f"1. List the fastest-moving items for your {label}. Ask two suppliers for sample quality, minimum order, delivery time and return terms.",
               f"1. {label} ke fast-selling items likhein. Do suppliers se sample, minimum order, delivery time aur returns poochhein."),
            tr("2. Start with a small order. Track daily sales and damaged or expired units so cash is not tied up in slow stock.",
               "2. Chhota order lein. Daily sales aur damage ya expiry note karein taaki slow stock mein paisa na phase."),
            tr("3. Reorder when stock reaches average daily use × delivery days plus a buffer. Review weekly.",
               "3. Daily average use × delivery days mein buffer jodein. Stock itna bache toh reorder karein. Har hafte review karein."),
        ]
    if topic in ("customers", "online") or (topic == "expand" and expansion == "online"):
        return [
            tr(f"**Test demand for your {label}**", f"**{label} ki demand test karein**"),
            tr("1. Pick one customer group and three products or services. Show real photos, prices, delivery area and return terms.",
               "1. Ek customer group aur teen products ya services chunein. Photos, price, delivery area aur return terms dikhayein."),
            tr("2. Try direct orders for repeat customers or a marketplace for wider reach. Compare commissions, delivery costs and returns before choosing.",
               "2. Regular customers ke liye direct orders ya naye customers ke liye marketplace test karein. Commission, delivery aur returns compare karein."),
            tr("3. Run a one-week trial. Track enquiries, paid orders and money left after costs. Expand only the channel that brings sustainable orders.",
               "3. Ek hafte ka trial karein. Enquiries, paid orders aur cost ke baad bachi rakam note karein. Fayde wala channel badhayein."),
        ]
    if topic == "expand" or (topic == "plan" and stage == "existing" and expansion):
        target = branch.get("city")
        return [
            tr(f"**Expansion options for your {label}**", f"**{label} badhane ke options**"),
            tr(f"1. Test demand in {target} with a small order pilot before signing a lease." if target else
               "1. If the current shop has spare capacity, test delivery or online orders first. If customers face long waits, compare extra staff with more space.",
               f"1. {target} mein lease se pehle chhote order pilot se demand check karein." if target else
               "1. Capacity hai toh delivery ya online orders test karein. Waiting zyada hai toh extra staff aur badi jagah compare karein."),
            tr("2. For a second site, estimate rent, staffing and stock separately. Compare the extra monthly cost with orders from new customers, excluding sales shifted from the first site.",
               "2. Nayi branch ka rent, staff aur stock alag jodein. Purani shop se shift hui sales ko nayi demand na ginein."),
            tr("3. List each existing registration and the address it covers. Ask the issuing authority whether the change needs an amendment or a separate application before filing.",
               "3. Har registration ka address dekhein. Authority se confirm karein ki amendment chahiye ya alag application."),
        ]
    if stage == "existing":
        return [
            tr(f"**Start with what will change at your {label}**", f"**{label} mein kya badlega**"),
            tr("1. Compare current sales, costs and customer requests. Pick one goal, such as more orders, lower waste or a new location.",
               "1. Sales, costs aur customer requests dekhein. Ek goal chunein, jaise orders badhana, waste kam karna ya nayi location."),
            tr("2. Test one change on a small scale. Compare profit, turnaround time and repeat orders against the current business.",
               "2. Chhote level par ek change test karein. Profit, delivery time aur repeat orders pehle se compare karein."),
            tr("3. Before changing the address, activity or workforce, check which existing registrations need an update.",
               "3. Address, activity ya staff badalne se pehle existing registrations ke updates check karein."),
        ]
    return [
        tr(f"**First steps for your {label}**", f"**{label} ke pehle steps**"),
        tr("1. Decide who will buy, what you will sell and where you will operate. These details determine which approvals to check.",
           "1. Customer, product aur kaam ki jagah decide karein. Inse pata chalega kaunsi approvals check karni hain."),
        tr("2. Verify local permissions for that address before committing to rent or equipment. Compare setup costs and monthly expenses with realistic sales.",
           "2. Rent ya equipment final karne se pehle address ki local permissions check karein. Setup aur monthly costs ko expected sales se compare karein."),
        tr("3. Prepare address and ownership records, check the relevant portals and keep each acknowledgement. Start with a small trial once required approvals are in place.",
           "3. Address aur ownership records ready rakhein. Relevant portals check karein aur receipts sambhalein. Zaroori approvals ke baad chhota trial karein."),
    ]
