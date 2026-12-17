import json
import sqlite3
from datetime import datetime
from typing import Any

from config import DATA_DIR, DB_PATH
from db import db_transaction, get_connection, utc_now_iso

CURRICULUM_VERSION = "2026.12-60h-v2"

MODULES_SPEC: list[dict[str, Any]] = [
    {
        "code": "MOD-01",
        "title": "Workshop Foundations, Tools and Safety",
        "description": (
            "Proposed introductory module preparing ITI and Polytechnic learners to enter a "
            "two-wheeler service workshop, identify common hand tools, select appropriate PPE, "
            "maintain a clean workstation, and follow trainer instructions safely. Adapted from "
            "ASDC and DGT/Bharat Skills reference frameworks as a 60-hour introductory programme "
            "(does not confer ASDC or DGT certification)."
        ),
        "learning_objectives": (
            "Follow workshop entry and conduct rules; Identify common hand tools and their uses; "
            "Select suitable personal protective equipment; Prepare and maintain a clean workstation; "
            "Identify workshop hazards and report them promptly."
        ),
        "planned_hours": 8.0,
        "learn_hours": 3.5,
        "practise_hours": 3.0,
        "prove_hours": 1.5,
        "topics": [
            "Workshop conduct and bay discipline",
            "Personal protective equipment (PPE)",
            "Tool identification and handling",
            "General workshop safety and housekeeping",
            "Hazard recognition and incident reporting",
        ],
        "practical_activities": [
            "Identify common hand tools and measuring instruments",
            "Match tools to their correct workshop uses",
            "Select appropriate PPE for mechanical and electrical tasks",
            "Prepare a safe, tidy workstation",
            "Identify hazards in a simulated or real workshop scene",
            "Clean the workstation and return tools to the shadow board",
        ],
        "assessment_evidence": [
            "Module 1 tool-identification and safety quiz",
            "PPE selection checklist",
            "Trainer-observed workstation preparation",
            "Workshop safety assessment record",
        ],
        "safety_notes": (
            "Closed-toe safety shoes and eye protection are mandatory in active service bays. "
            "Report spills, damaged cables, or unstable vehicle stands immediately to the trainer."
        ),
        "safety_restrictions": (
            "SAFETY RESTRICTION: Learners must NOT operate vehicle lifts, bench grinders, "
            "compressed-air tools, or powered workshop machinery without specific trainer instruction "
            "and direct authorisation."
        ),
        "lessons": [
            {
                "title": "Workshop Conduct and Bay Discipline",
                "duration_minutes": 45,
                "diagram_url": "/static/diagrams/mod1-workshop-zones-ppe.svg",
                "learning_outcomes": (
                    "Describe workshop zones and work bays; Follow reporting-on-time and job-card "
                    "instructions; Apply tool-shadow-board discipline and housekeeping rules."
                ),
                "content": (
                    "A two-wheeler service workshop is an active technical environment where multiple "
                    "vehicles, tools, oils, and electrical systems are handled at the same time. "
                    "Understanding bay layout keeps everyone safe and productive. Typical zones include "
                    "vehicle intake, petrol servicing bays, a marked EV inspection bay, a tool room or "
                    "shadow board, a parts/consumables counter, and a sealed waste-oil/battery storage area.\n\n"
                    "Bay discipline starts before touching any vehicle. Learners must arrive on time, "
                    "attend the trainer's safety briefing, and read the assigned work instruction or job card "
                    "before picking up tools. Never start work on a vehicle without trainer authorisation. "
                    "Keep walkways, doorways, and fire exits completely clear of toolboxes, hoses, and removed parts."
                ),
                "procedures": [
                    "Report to the workshop on time in clean work clothing and closed-toe safety shoes.",
                    "Attend the trainer's bay allocation briefing and review the assigned task sheet.",
                    "Inspect your assigned bay: confirm clear floor space, adequate lighting, and stable centre-stand surface.",
                    "Collect only the tools needed for the task from the tool shadow board and place them neatly on a tray.",
                    "Keep removed fasteners and small parts inside a labelled magnetic tray—never on the floor.",
                    "After trainer sign-off, wipe down tools, clean the bench and floor, and return every tool to its shadow-board outline.",
                ],
                "examples": (
                    "Example: When checking a scooter's tyre pressure and brakes, place a parts tray next to the bay, "
                    "keep the walkway behind the vehicle clear, and return the pressure gauge to its exact hook immediately after recording the reading."
                ),
                "common_mistakes": (
                    "Leaving spanners on a vehicle seat or floor; blocking walkways with air hoses; starting work on a "
                    "second vehicle without trainer permission; mixing fasteners from different assemblies."
                ),
                "safety_notes": (
                    "Never run, engage in horseplay, or use mobile phones casually inside active bays. "
                    "Always obtain explicit trainer authorisation before moving a vehicle or starting an inspection."
                ),
                "summary": (
                    "Good workshop conduct combines punctuality, reading instructions first, keeping bays and "
                    "walkways clear, respecting trainer authorisation, and returning tools to the shadow board."
                ),
                "knowledge_checks": [
                    {
                        "q": "Where should removed nuts, bolts, and valve caps be placed during a task?",
                        "options": ["On the bay floor", "In a labelled parts tray", "In your trouser pocket"],
                        "answer": "In a labelled parts tray",
                    },
                    {
                        "q": "True or False: A trainee may switch to a different vehicle bay without telling the trainer.",
                        "options": ["True", "False"],
                        "answer": "False",
                    },
                ],
            },
            {
                "title": "Personal Protective Equipment",
                "duration_minutes": 45,
                "diagram_url": "/static/diagrams/mod1-workshop-zones-ppe.svg",
                "learning_outcomes": (
                    "Select suitable PPE for mechanical, fluid, and low-voltage tasks; Explain why loose "
                    "clothing and jewellery must be removed; Recognise the limitations of PPE."
                ),
                "content": (
                    "Personal Protective Equipment (PPE) is your last line of defence against workshop hazards. "
                    "Core workshop PPE includes closed-toe safety shoes (to protect against dropped tools and "
                    "vehicle stands), ANSI/EN-rated safety glasses (to shield eyes from fluids, dust, and spring clips), "
                    "and task-appropriate gloves (nitrile gloves for engine oil/brake fluid; mechanics' gloves for sharp edges; "
                    "approved insulated gloves only for authorised electrical checks).\n\n"
                    "Work clothing should fit snugly without torn edges. Always remove rings, metal bracelets, watches, "
                    "neck chains, and tie back long hair before approaching rotating wheels, chains, or battery terminals—metal "
                    "jewellery can snag on moving parts or cause severe short-circuit burns across battery terminals. "
                    "Remember that PPE reduces injury severity; it does NOT replace safe procedures or trainer supervision."
                ),
                "procedures": [
                    "Put on closed-toe safety shoes and fitted workshop clothing before entering the service floor.",
                    "Remove watches, rings, metal chains, and secure loose sleeves or long hair.",
                    "Inspect safety glasses for clean lenses and put them on before handling tools, fluids, or batteries.",
                    "Choose the right glove for the job: nitrile for oil/fluids, cut-resistant for mechanical handling, or trainer-approved insulated gloves for electrical checks.",
                    "Replace torn or oil-soaked disposable gloves promptly and wash hands after removing gloves.",
                ],
                "examples": (
                    "Example: Before inspecting a 12V battery, remove your wristwatch and ring, wear safety glasses to protect "
                    "against electrolyte splashes, and put on clean dry gloves."
                ),
                "common_mistakes": (
                    "Wearing open sandals or slippers in the bay; keeping safety glasses pushed onto your forehead instead of over "
                    "your eyes; wearing metal watches near 12V batteries; assuming gloves allow touching unsafe live EV circuits."
                ),
                "safety_notes": (
                    "PPE has limits: standard mechanics' gloves do NOT protect against high-voltage electric shock. "
                    "Never rely on PPE to attempt tasks outside your approved training boundary."
                ),
                "summary": (
                    "Wear safety shoes, safety glasses, snug clothing, and task-matched gloves; remove metal jewellery; "
                    "and treat PPE as protection alongside—never instead of—safe procedures."
                ),
                "knowledge_checks": [
                    {
                        "q": "Why must metal rings and watches be removed before working near batteries or rotating wheels?",
                        "options": ["They can scratch paintwork only", "They can snag on parts or cause short-circuit burns", "They slow down typing"],
                        "answer": "They can snag on parts or cause short-circuit burns",
                    },
                    {
                        "q": "True or False: Standard cloth or nitrile gloves protect a beginner from EV high-voltage shock.",
                        "options": ["True", "False"],
                        "answer": "False",
                    },
                ],
            },
            {
                "title": "Tool Identification and Handling",
                "duration_minutes": 60,
                "diagram_url": "/static/diagrams/mod1-hand-tools-guide.svg",
                "learning_outcomes": (
                    "Identify open-end spanners, ring spanners, socket sets, screwdrivers, pliers, torque wrenches, "
                    "feeler gauges, tyre gauges, and multimeters; Select the right tool size and inspect tools before use."
                ),
                "content": (
                    "Using the correct hand tool prevents stripped fasteners, damaged components, and bruised knuckles. "
                    "Two-wheelers mainly use metric fasteners. Key tools include:\n"
                    "• Open-end spanners: two-point contact for light access where a ring cannot slip over.\n"
                    "• Ring spanners & 6-point sockets: grip all six flats of a hex nut/bolt—always prefer these for tight fasteners.\n"
                    "• Screwdrivers (Phillips/Pozidriv/Flat): tip width and thickness must match the screw slot snugly.\n"
                    "• Pliers (combination, long-nose, circlip): for gripping or clips—never use pliers to turn hex nuts.\n"
                    "• Torque wrench: measures tightening force to a manufacturer's model-dependent specification; reset to the lowest scale mark after use.\n"
                    "• Feeler gauge: precision steel blades for checking clearances (e.g. valve/spark-plug gap per manual).\n"
                    "• Tyre-pressure gauge & digital multimeter: calibrated inspection instruments handled carefully without dropping."
                ),
                "procedures": [
                    "Check the job sheet and visually confirm the fastener head type and metric size.",
                    "Inspect the tool before use: check for cracked sockets, splayed spanner jaws, or damaged screwdriver tips.",
                    "Seat the ring spanner or socket squarely on the fastener; pull toward your body with balanced stance rather than pushing blindly.",
                    "Use a torque wrench only under trainer guidance and stop immediately at the first click/beep.",
                    "Wipe tools dry with a clean cloth after use, reset any adjustable torque wrench to minimum setting, and return to the shadow board.",
                ],
                "examples": (
                    "Example: When loosening a tight drain plug or axle nut, choose a 6-point socket or ring spanner of the exact "
                    "metric size rather than an adjustable spanner or open-end jaw."
                ),
                "common_mistakes": (
                    "Using an adjustable wrench or pliers on tight nuts (rounds corners); slipping a pipe onto a ratchet handle "
                    "(overloads mechanism); using a flat screwdriver as a chisel or pry bar; storing a click torque wrench wound up."
                ),
                "safety_notes": (
                    "Never use cracked sockets, mushroomed chisels, or taped-up damaged electrical probes. "
                    "Tag and hand defective tools to the trainer immediately. Do not operate powered or air tools without authorisation."
                ),
                "summary": (
                    "Match the exact metric tool to the fastener, inspect tools before use, pull rather than push where possible, "
                    "never misuse measuring tools or torque wrenches, and clean/return tools properly."
                ),
                "knowledge_checks": [
                    {
                        "q": "Which tool gives the safest grip on a tight six-sided bolt head?",
                        "options": ["Combination pliers", "6-point socket or ring spanner", "Adjustable wrench"],
                        "answer": "6-point socket or ring spanner",
                    },
                    {
                        "q": "True or False: Using a metal pipe over a standard ratchet handle is safe for stubborn bolts.",
                        "options": ["True", "False"],
                        "answer": "False",
                    },
                ],
            },
            {
                "title": "General Workshop Safety and Housekeeping",
                "duration_minutes": 45,
                "diagram_url": "/static/diagrams/mod1-workshop-zones-ppe.svg",
                "learning_outcomes": (
                    "Prevent slips, trips, oil spills, and fire hazards; Locate fire extinguishers and emergency exits; "
                    "Handle used oil and battery waste safely and report incidents immediately."
                ),
                "content": (
                    "Most workshop injuries are preventable slips, trips, burns, or improper chemical handling. "
                    "Oil drips, coolant spots, and loose air hoses cause falls—clean every spill immediately with absorbent "
                    "granules or rags and dispose of oily rags in a covered metal bin.\n\n"
                    "Fire prevention requires keeping petrol vapours, oily cloths, and aerosol sprays far away from sparks, "
                    "grinders, or open flames. Know the location of workshop emergency exits, the main electrical shut-off, "
                    "eyewash station, first-aid kit, and fire extinguishers (CO2 / Dry Chemical Powder for fuel and electrical fires—never "
                    "spray water onto petrol or electrical fires). Always segregate waste: used engine oil goes into sealed waste drums, "
                    "and old batteries go to designated hazardous-waste storage."
                ),
                "procedures": [
                    "At the start of every session, locate the nearest emergency exit, first-aid box, eyewash, and fire extinguisher.",
                    "Place a drip tray underneath any vehicle before inspecting or servicing fluids.",
                    "If oil or fluid spills on the floor, place a warning cone, contain it with absorbent material, clean thoroughly, and degrease.",
                    "Dispose of used oil in the labelled waste-oil drum and oily rags in the closed metal waste bin.",
                    "If any injury, spark, smoke, or unsafe stand occurs, stop work, alert the trainer immediately, and follow emergency instructions.",
                ],
                "examples": (
                    "Example: If a small amount of oil drips beside a stand, immediately cover it with absorbent material and wipe it dry "
                    "before another trainee walks past carrying a wheel."
                ),
                "common_mistakes": (
                    "Pouring used engine oil into water drains; storing petrol containers near electrical switches; "
                    "stacking boxes in front of fire extinguishers; hiding minor cuts or near-misses instead of reporting them."
                ),
                "safety_notes": (
                    "Never use water on fuel or electrical fires. Do not attempt to fight a spreading fire—raise the alarm, "
                    "alert the trainer, and evacuate via the nearest clear exit."
                ),
                "summary": (
                    "Good housekeeping prevents slips and fires. Contain spills immediately, dispose of oil and battery waste responsibly, "
                    "keep exits clear, and report every hazard or incident to the trainer."
                ),
                "knowledge_checks": [
                    {
                        "q": "What should you do first if engine oil spills on the workshop floor?",
                        "options": ["Wash it into a drain with water", "Mark/contain it and clean it thoroughly with absorbent", "Ignore it until the end of the day"],
                        "answer": "Mark/contain it and clean it thoroughly with absorbent",
                    },
                    {
                        "q": "True or False: Water is safe to pour onto a burning petrol or electrical fire.",
                        "options": ["True", "False"],
                        "answer": "False",
                    },
                ],
            },
        ],
    },
    {
        "code": "MOD-02",
        "title": "Petrol Two-Wheeler Servicing",
        "description": (
            "Proposed introductory module covering four-stroke petrol engine fundamentals, "
            "engine oil purpose and level checks, tyre and wheel inspection, visual brake inspection, "
            "and routine periodic service checklists using manufacturer-manual specifications."
        ),
        "learning_objectives": (
            "Identify the major components of a four-stroke petrol engine; Explain the purpose of engine oil; "
            "Inspect tyre condition and cold pressure; Understand basic brake inspection; "
            "Follow a routine service checklist; Record observations accurately."
        ),
        "planned_hours": 14.0,
        "learn_hours": 4.5,
        "practise_hours": 7.5,
        "prove_hours": 2.0,
        "topics": [
            "Four-stroke engine fundamentals",
            "Engine oil and lubrication",
            "Tyre inspection and cold pressure",
            "Drum and disc brake inspection",
            "Routine servicing checklist",
            "Basic maintenance documentation",
        ],
        "practical_activities": [
            "Identify major external four-stroke engine components",
            "Locate manufacturer oil specifications in the service manual",
            "Inspect tyre tread wear indicators, cracks, and valve stems",
            "Measure cold tyre pressure under trainer supervision",
            "Inspect engine oil level via dipstick or sight glass",
            "Observe or assist with supervised engine oil draining and refilling",
            "Perform visual drum and disc brake inspection",
            "Complete a basic routine inspection sheet",
        ],
        "assessment_evidence": [
            "Module 2 petrol servicing knowledge quiz",
            "Tyre inspection checklist record",
            "Engine oil inspection record",
            "Trainer-observed servicing activity assessment",
        ],
        "safety_notes": (
            "Allow hot exhaust pipes, cylinder fins, and engine oil to cool before handling. "
            "Support the two-wheeler securely on a level centre stand or approved paddock stand."
        ),
        "safety_restrictions": (
            "SAFETY RESTRICTIONS: Never guess oil grades, capacities, or tyre-pressure values—always check "
            "the vehicle's manufacturer manual or specification label (all values are model-dependent). "
            "Oil changes, brake adjustments, and wheel work require trainer supervision and final safety checks before release."
        ),
        "lessons": [
            {
                "title": "Four-Stroke Engine Fundamentals",
                "duration_minutes": 60,
                "diagram_url": "/static/diagrams/mod2-four-stroke-cycle.svg",
                "learning_outcomes": (
                    "Identify cylinder, piston, crankshaft, valves, spark plug, air filter, and cooling system; "
                    "Explain intake, compression, power, and exhaust strokes in simple terms."
                ),
                "content": (
                    "Most modern petrol motorcycles and scooters use a four-stroke internal combustion engine. "
                    "The engine converts chemical energy in petrol into mechanical rotation at the crankshaft to drive the rear wheel. "
                    "Major components include the cylinder block, piston and connecting rod, crankshaft, cylinder head with intake and "
                    "exhaust valves, spark plug, air filter assembly, and cooling fins (air-cooled) or radiator/coolant passages (liquid-cooled).\n\n"
                    "Each cycle takes four piston strokes (two crankshaft turns):\n"
                    "1. Intake: Intake valve opens; piston moves down, drawing clean filtered air-fuel mixture into the cylinder.\n"
                    "2. Compression: Both valves close; piston moves up, compressing the mixture.\n"
                    "3. Power: Spark plug ignites the compressed mixture; expanding gas forces the piston down, turning the crankshaft.\n"
                    "4. Exhaust: Exhaust valve opens; piston moves up, pushing burned gases out through the exhaust system."
                ),
                "procedures": [
                    "Confirm ignition is OFF, key is removed, and the two-wheeler is stable on its centre stand.",
                    "Walk around the engine bay and point out the air-filter housing, cylinder head, spark-plug cap, crankcase, and exhaust.",
                    "Identify whether the model uses air cooling (external fins) or liquid cooling (radiator and coolant reservoir).",
                    "Trace the airflow path from air intake -> air filter -> throttle body/carburettor -> cylinder -> exhaust.",
                ],
                "examples": (
                    "Example: A clogged air filter restricts air during the Intake stroke, leading to poor pickup and higher fuel consumption—which is why periodic air-filter inspection appears on routine service sheets."
                ),
                "common_mistakes": (
                    "Confusing the Power stroke with the Compression stroke; touching hot exhaust headers shortly after a test run; "
                    "pulling HT spark-plug leads roughly by the wire instead of the boot."
                ),
                "safety_notes": (
                    "Exhaust mufflers and cylinder fins stay hot long after switching off the engine. "
                    "Never test for spark near open fuel containers or fuel lines."
                ),
                "summary": (
                    "A four-stroke petrol engine repeats Intake, Compression, Power, and Exhaust using valves, piston, crankshaft, "
                    "spark ignition, filtered air, and cooling."
                ),
                "knowledge_checks": [
                    {
                        "q": "During which stroke does the spark plug ignite the compressed air-fuel mixture?",
                        "options": ["Intake", "Power", "Exhaust"],
                        "answer": "Power",
                    },
                    {
                        "q": "True or False: Both intake and exhaust valves stay open during the Compression stroke.",
                        "options": ["True", "False"],
                        "answer": "False",
                    },
                ],
            },
            {
                "title": "Engine Oil and Lubrication",
                "duration_minutes": 60,
                "diagram_url": "/static/diagrams/mod2-four-stroke-cycle.svg",
                "learning_outcomes": (
                    "Explain why engine oil is critical; Locate model-dependent oil specifications in a manual; "
                    "Check oil level accurately via dipstick or sight glass and describe safe used-oil disposal."
                ),
                "content": (
                    "Engine oil performs four vital jobs: reducing friction between moving metal parts, carrying away heat, "
                    "cleaning internal deposits, and helping seal piston rings. Without clean oil at the right level, engine wear happens rapidly.\n\n"
                    "Oil grade (viscosity, e.g. multi-grade specifications) and oil capacity are strictly MODEL-DEPENDENT. "
                    "Never guess an oil grade or fill volume—always look up the exact manufacturer service manual or owner's handbook "
                    "for the specific two-wheeler model (especially because many wet-clutch motorcycles require specific clutch-compatible oil standards).\n\n"
                    "Before checking oil level, place the vehicle upright on level ground (follow the model's exact check procedure—some manuals "
                    "specify wiping and resting the dipstick without screwing it in, while others use a sight glass). When assisting with a "
                    "supervised oil change, inspect the drain plug threads and sealing washer, collect used oil in a pan, and transfer it to a sealed waste-oil drum."
                ),
                "procedures": [
                    "Park the two-wheeler on level ground on its centre stand and allow hot oil to cool to a safe handling temperature.",
                    "Look up the model-dependent oil grade, capacity, and dipstick/sight-glass check method in the manufacturer manual.",
                    "Clean around the filler cap/dipstick before opening so dirt cannot fall into the crankcase.",
                    "Check level using the sight glass or wiped dipstick per the manual (full vs low marks) and record the observation.",
                    "If performing a supervised oil change: place drain pan, wear nitrile gloves and safety glasses, inspect drain washer, tighten drain plug to model-dependent torque with trainer verification, and store used oil in sealed waste drum.",
                ],
                "examples": (
                    "Example: Two commuter models in the same workshop may require different oil capacities and dipstick check methods "
                    "(screwed-in vs resting)—checking the model manual avoids overfilling or underfilling."
                ),
                "common_mistakes": (
                    "Checking oil level while the bike is leaning on a side stand; guessing an oil grade instead of checking the manual; "
                    "over-tightening the aluminium crankcase drain plug and stripping threads; pouring used oil into floor drains."
                ),
                "safety_notes": (
                    "Hot engine oil causes severe burns. Wear nitrile gloves and safety glasses. "
                    "All drain-plug torque checks and oil changes require trainer supervision."
                ),
                "summary": (
                    "Engine oil lubricates, cools, cleans, and seals. Always use the manufacturer manual for model-dependent oil grades, "
                    "capacities, and check procedures, and dispose of used oil in sealed drums."
                ),
                "knowledge_checks": [
                    {
                        "q": "Where should a technician obtain the correct engine oil grade and fill quantity?",
                        "options": ["Guess from memory", "The vehicle manufacturer manual", "Use the same grade for every bike"],
                        "answer": "The vehicle manufacturer manual",
                    },
                    {
                        "q": "True or False: Checking engine oil on a side stand gives an accurate oil level reading.",
                        "options": ["True", "False"],
                        "answer": "False",
                    },
                ],
            },
            {
                "title": "Tyre and Wheel Inspection",
                "duration_minutes": 60,
                "diagram_url": "/static/diagrams/mod2-tyre-brake-checks.svg",
                "learning_outcomes": (
                    "Inspect tyre tread depth, wear indicators, sidewalls, and valve stems; Explain why cold tyre "
                    "pressure matters; Locate model-dependent PSI/kPa values from vehicle labels or manuals."
                ),
                "content": (
                    "Tyres are the vehicle's only contact patch with the road, directly affecting braking, cornering, and stability. "
                    "During inspection, check both front and rear tyres thoroughly: examine the tread surface for embedded nails, stones, "
                    "or uneven wear; locate the Tread Wear Indicators (TWI) inside the tread grooves; inspect both sidewalls for weather "
                    "cracks, cuts, or impact bulges; and check the valve stem and dust cap for leaks or cracking.\n\n"
                    "Tyre pressure must always be measured when the tyres are COLD (before riding or after sitting parked), because riding "
                    "heats the air inside and raises pressure temporarily. Correct front and rear pressures (measured in PSI or kPa) are "
                    "MODEL-DEPENDENT and also vary between solo and pillion/load conditions—never use a universal pressure number. Always check "
                    "the swingarm/under-seat specification sticker or manufacturer manual."
                ),
                "procedures": [
                    "Stabilise the two-wheeler on its centre stand and confirm the tyres are cold.",
                    "Rotate each wheel slowly by hand while inspecting the full circumference of tread and both sidewalls for cuts, bulges, cracks, or punctures.",
                    "Check tread wear indicators (TWI) and note whether tread is approaching the wear bar.",
                    "Look up the exact model-dependent cold front and rear pressures (PSI/kPa) on the vehicle placard or manual.",
                    "Remove valve cap, press the calibrated tyre gauge squarely onto the valve stem, record the reading, adjust air under trainer supervision, recheck, and refit the dust cap.",
                ],
                "examples": (
                    "Example: A rear tyre on a scooter often carries a different recommended cold pressure than the front tyre, and may "
                    "list a separate figure for riding with a pillion—always read both values on the vehicle's specification sticker."
                ),
                "common_mistakes": (
                    "Applying a single 'standard' PSI number to all vehicles; checking pressure right after a test ride when tyres are hot; "
                    "forgetting to refit valve dust caps; neglecting to inspect the inner sidewall."
                ),
                "safety_notes": (
                    "Wear safety glasses when using compressed air or inflating tyres. Never exceed the maximum inflation pressure moulded "
                    "on the tyre sidewall, and perform inflation checks under trainer supervision."
                ),
                "summary": (
                    "Inspect tread, TWI bars, sidewalls, and valves carefully. Always measure cold pressure and follow the model-dependent "
                    "manufacturer specification on the vehicle label or manual."
                ),
                "knowledge_checks": [
                    {
                        "q": "When should tyre pressure be measured to compare accurately against manufacturer specs?",
                        "options": ["When the tyres are cold", "Right after high-speed riding", "Only while two riders sit on the bike"],
                        "answer": "When the tyres are cold",
                    },
                    {
                        "q": "True or False: All petrol scooters and motorcycles share the same universal tyre pressure.",
                        "options": ["True", "False"],
                        "answer": "False",
                    },
                ],
            },
            {
                "title": "Brake Inspection and Routine Servicing",
                "duration_minutes": 75,
                "diagram_url": "/static/diagrams/mod2-tyre-brake-checks.svg",
                "learning_outcomes": (
                    "Distinguish drum and disc brake inspection points; Check lever/pedal free play and hydraulic fluid "
                    "sight glass; Follow a structured routine servicing checklist with safety-critical sign-off."
                ),
                "content": (
                    "Two-wheelers use mechanical drum brakes, hydraulic disc brakes, or a combination of both (including CBS/ABS systems). "
                    "Because brakes are safety-critical, every inspection observation must be accurate and verified by a trainer.\n\n"
                    "On drum brakes, inspect the brake cable or linkage rod for fraying/binding, check lever/pedal free play against the "
                    "model-dependent manual specification, and view the external drum wear-indicator arrow when the brake is applied. "
                    "On hydraulic disc brakes, inspect the brake disc rotor for deep scoring or warping, visually check pad lining thickness "
                    "through the calliper inspection window against the manual's wear groove, inspect the master cylinder sight glass for "
                    "fluid level and colour, and check flexible brake hoses for cracks or damp leaks.\n\n"
                    "A routine servicing checklist ties these inspections together alongside lights, horn, chain slack/lubrication, and fasteners."
                ),
                "procedures": [
                    "Place the vehicle securely on its centre stand and test front lever and rear pedal firmness and free play.",
                    "Compare lever/pedal free play and drum wear-indicator position with the manufacturer manual (model-dependent).",
                    "Inspect disc rotor surface, pad wear grooves, brake fluid sight glass level, and hose joints for leaks.",
                    "Complete remaining routine inspection items (controls, lights, horn, chain condition, visible leaks) on the service checklist.",
                    "Present any worn pads, leaking seals, or out-of-spec free play to the supervising trainer before any adjustment or vehicle release.",
                ],
                "examples": (
                    "Example: A spongy front brake lever combined with a low master-cylinder sight glass and dampness around a banjo bolt "
                    "must be flagged immediately on the inspection sheet for trainer-supervised hydraulic service—never released for riding."
                ),
                "common_mistakes": (
                    "Guessing brake wear limits instead of checking the pad wear groove or manual; blowing brake dust with compressed air; "
                    "touching hot brake discs right after riding; adjusting brakes without trainer verification."
                ),
                "safety_notes": (
                    "Do NOT inhale brake dust or use compressed air to clean brake assemblies. Brake adjustments and hydraulic work require "
                    "trainer supervision and a verified safety check before vehicle release."
                ),
                "summary": (
                    "Inspect drum and disc brakes systematically, compare free play and wear indicators against model-dependent manuals, "
                    "check hydraulic hoses for leaks, and obtain trainer sign-off on all safety-critical items."
                ),
                "knowledge_checks": [
                    {
                        "q": "What should you inspect on a hydraulic disc brake besides pad thickness?",
                        "options": ["Master-cylinder fluid level, hose condition, and leaks", "Only the horn switch", "Fuel cap seal"],
                        "answer": "Master-cylinder fluid level, hose condition, and leaks",
                    },
                    {
                        "q": "True or False: Compressed air should be used to blow dust off brake shoes and callipers.",
                        "options": ["True", "False"],
                        "answer": "False",
                    },
                ],
            },
        ],
    },
    {
        "code": "MOD-03",
        "title": "Electrical Fundamentals",
        "description": (
            "Proposed introductory module explaining basic electricity (voltage, current, resistance), "
            "12V battery basics and visual handling, wiring harnesses and fuses, and safe low-voltage "
            "multimeter operation on approved training circuits."
        ),
        "learning_objectives": (
            "Explain voltage, current, and resistance; Identify basic electrical components; "
            "Understand 12V batteries, wiring, and fuses; Read a simple wiring diagram; "
            "Understand basic multimeter operation; Recognise electrical hazards."
        ),
        "planned_hours": 8.0,
        "learn_hours": 3.5,
        "practise_hours": 3.5,
        "prove_hours": 1.0,
        "topics": [
            "Basic electricity (voltage, current, resistance, DC circuits)",
            "12V battery basics and safe handling",
            "Wiring harnesses, connectors and fuses",
            "Multimeter operation and safe low-voltage inspection",
            "Reading simple wiring diagrams",
        ],
        "practical_activities": [
            "Identify common 12V electrical components",
            "Trace a simple two-wheeler lighting or horn circuit diagram",
            "Identify blade/glass fuse ampere ratings and blown fuses",
            "Practise selecting multimeter dial modes and probe jacks",
            "Measure voltage safely on a trainer-approved 12V training supply",
            "Complete an electrical inspection record",
        ],
        "assessment_evidence": [
            "Module 3 electrical knowledge quiz",
            "12V component-identification activity",
            "Multimeter setup demonstration",
            "Trainer-recorded low-voltage measurement check",
        ],
        "safety_notes": (
            "Use approved low-voltage training circuits for beginner practice. "
            "Remove watches and rings, wear eye protection, and verify multimeter dial settings before every measurement."
        ),
        "safety_restrictions": (
            "SAFETY RESTRICTIONS: Never measure resistance (Ohms) or continuity on an energised circuit. "
            "Never bridge a blown fuse with wire or foil, and never fit a higher-rated fuse without manufacturer authorisation. "
            "All battery testing must follow approved workshop procedures."
        ),
        "lessons": [
            {
                "title": "Basic Electricity",
                "duration_minutes": 45,
                "diagram_url": "/static/diagrams/mod3-basic-dc-circuit.svg",
                "learning_outcomes": (
                    "Define voltage (V), current (A), and resistance (Ω) in simple workshop terms; "
                    "Distinguish conductors from insulators and trace a simple DC circuit loop."
                ),
                "content": (
                    "Electricity is the controlled flow of electric charge through a circuit. Two-wheelers rely on Direct Current (DC) "
                    "supplied by a 12V auxiliary battery and charging system (in petrol bikes) or DC-DC converter (in EVs).\n\n"
                    "Three core quantities describe every circuit:\n"
                    "• Voltage (Volts, V): The electrical 'push' or pressure driving charge around the circuit.\n"
                    "• Current (Amperes, A): The rate of electrical flow through the wire and load.\n"
                    "• Resistance (Ohms, Ω): Opposition to current flow—helpful in loads like bulbs, harmful when caused by corroded terminals.\n\n"
                    "Conductors (copper wire, brass terminals, steel frame ground) allow easy current flow, while insulators "
                    "(plastic wire sheathing, rubber boots, connector housings) prevent unintended contact and short circuits. "
                    "A working circuit needs a power source, fuse protection, switch/control, load (lamp/horn), and a complete return path."
                ),
                "procedures": [
                    "Examine a simple 12V training board and identify power source, fuse, switch, load, and return wire.",
                    "Trace the positive (+) path from battery through fuse and switch to the load.",
                    "Trace the negative (-) return path back to the battery negative terminal.",
                    "Identify which parts are conductors (metal pins/copper strands) and which are insulators (PVC sleeve/plastic coupler).",
                ],
                "examples": (
                    "Example: If a horn button is pressed and nothing happens, a missing ground return wire or corroded connector adds "
                    "unwanted resistance and breaks the complete circuit loop."
                ),
                "common_mistakes": (
                    "Confusing voltage (V) with current (A); forgetting that a circuit needs both supply and return (ground) paths to work; "
                    "ignoring cracked wire insulation."
                ),
                "safety_notes": (
                    "Even a 12V battery can deliver high short-circuit current if positive touches negative directly, producing sparks and hot wires."
                ),
                "summary": (
                    "Voltage pushes, current flows, resistance opposes. Safe DC circuits depend on intact conductors, undamaged insulation, "
                    "and a complete loop from source through protection and load back to ground."
                ),
                "knowledge_checks": [
                    {
                        "q": "Which electrical property represents the 'pressure' pushing electric charge through a circuit?",
                        "options": ["Resistance (Ohms)", "Voltage (Volts)", "Insulation"],
                        "answer": "Voltage (Volts)",
                    },
                    {
                        "q": "True or False: Damaged plastic insulation around a copper wire can cause a short circuit against the metal frame.",
                        "options": ["True", "False"],
                        "answer": "True",
                    },
                ],
            },
            {
                "title": "Battery Basics and Safe Handling",
                "duration_minutes": 45,
                "diagram_url": "/static/diagrams/mod3-basic-dc-circuit.svg",
                "learning_outcomes": (
                    "Identify positive (+) and negative (-) terminals and casing defects on a 12V battery; "
                    "Perform safe visual inspection and understand terminal disconnection order."
                ),
                "content": (
                    "A 12V auxiliary battery stores chemical energy to power the starter motor, ignition, lights, horn, and instrument cluster. "
                    "Always identify the positive (+) terminal (often marked red or '+') and negative (-) terminal (marked black or '-') before connecting leads.\n\n"
                    "Visual inspection comes before any electrical test: check the casing for cracks, bulging, or electrolyte dampness; "
                    "check terminal clamps for looseness or white/green corrosion; and check that vent tubes (if fitted) are unobstructed. "
                    "When disconnecting a 12V battery under trainer supervision, disconnect the NEGATIVE (-) terminal first so a spanner touching "
                    "the metal frame cannot cause a short-circuit spark; when reconnecting, fit POSITIVE (+) first and NEGATIVE (-) last."
                ),
                "procedures": [
                    "Wear safety glasses and gloves, remove metal watches/rings, and confirm ignition is OFF.",
                    "Inspect the 12V battery casing for cracks, swelling, or leakage—stop and report to trainer if damaged.",
                    "Check positive (+) and negative (-) markings, clamp tightness, and terminal corrosion.",
                    "Confirm battery hold-down strap/bracket is secure and vent hose (if present) is routed cleanly.",
                    "Follow trainer instructions if charging is required—charge only in a ventilated area with charger switched OFF before clamping/unclamping.",
                ],
                "examples": (
                    "Example: A swollen or cracked 12V battery casing must never be put straight onto a charger—flag it to the supervising trainer immediately."
                ),
                "common_mistakes": (
                    "Disconnecting the positive terminal before negative (risks shorting spanner to frame); laying metal tools across the top of a battery; "
                    "smoking or creating sparks near charging batteries."
                ),
                "safety_notes": (
                    "Batteries contain corrosive chemicals and can emit flammable gas while charging. Keep sparks away and never open sealed maintenance-free batteries."
                ),
                "summary": (
                    "Inspect casing, polarity, clamps, and mounting first; wear eye protection; keep metal tools off battery tops; "
                    "and follow negative-first disconnection under supervision."
                ),
                "knowledge_checks": [
                    {
                        "q": "Which 12V battery terminal should be disconnected first to reduce short-circuit risk against the frame?",
                        "options": ["Positive (+)", "Negative (-)", "Either terminal"],
                        "answer": "Negative (-)",
                    },
                    {
                        "q": "True or False: A cracked or bulging 12V battery casing should be placed immediately on a fast charger.",
                        "options": ["True", "False"],
                        "answer": "False",
                    },
                ],
            },
            {
                "title": "Wiring Harnesses, Connectors and Fuses",
                "duration_minutes": 50,
                "diagram_url": "/static/diagrams/mod3-basic-dc-circuit.svg",
                "learning_outcomes": (
                    "Explain the purpose of wiring harnesses, couplers, switches, and fuses; Identify blown fuses; "
                    "Explain why fuses must never be bypassed or upsized."
                ),
                "content": (
                    "A wiring harness bundles insulated wires cleanly along the frame with protective sleeves, clips, and multi-pin connectors (couplers) "
                    "so wires do not rub against sharp edges or hot engine parts. Switches open or close circuits safely.\n\n"
                    "A fuse is a deliberate weak link sized in Amperes (A) to melt and open the circuit if excessive current flows due to a short circuit "
                    "or overload, protecting the harness from melting or catching fire. Each fuse slot is rated for a specific value in the manual/fuse-box lid. "
                    "If a fuse blows, NEVER wrap it in foil, bridge it with copper wire, or install a higher-ampere fuse—that defeats the safety protection "
                    "and risks a harness fire. Instead, report and inspect the circuit safely for the underlying fault."
                ),
                "procedures": [
                    "Switch ignition OFF before opening the fuse box or unplugging low-voltage connectors.",
                    "Read the fuse-box cover diagram to match each fuse slot to its circuit and rated Amperes.",
                    "Use a plastic fuse puller to remove a suspect fuse and inspect the internal metal link visually.",
                    "Check harness routing near the steering head and under-seat edges for pinched wires, loose couplers, or green pin corrosion.",
                    "Replace a blown fuse only with the exact manufacturer-specified rating after trainer-approved fault inspection.",
                ],
                "examples": (
                    "Example: If a headlight fuse blows repeatedly every time the handlebar turns left, inspect the harness near the steering stem for rubbed insulation."
                ),
                "common_mistakes": (
                    "Inserting a higher-ampere fuse 'so it stops blowing'; pulling connectors by the wires instead of releasing the locking tab; "
                    "taping over bare damaged wires permanently instead of reporting proper repair."
                ),
                "safety_notes": (
                    "NEVER bridge a fuse or fit an oversized fuse without manufacturer authorisation. Always switch ignition OFF before removing fuses or couplers."
                ),
                "summary": (
                    "Harnesses protect and route wires; couplers allow safe servicing; fuses protect circuits from overload fires and must never be bypassed or upsized."
                ),
                "knowledge_checks": [
                    {
                        "q": "If a specified 10A fuse blows twice, what is the correct workshop response?",
                        "options": ["Fit a 25A fuse", "Bridge it with copper wire", "Inspect the circuit for a short/overload and report to the trainer"],
                        "answer": "Inspect the circuit for a short/overload and report to the trainer",
                    },
                    {
                        "q": "True or False: Disconnecting a multi-pin coupler should be done by pressing its locking tab, not pulling the wires.",
                        "options": ["True", "False"],
                        "answer": "True",
                    },
                ],
            },
            {
                "title": "Multimeter and Basic Electrical Inspection",
                "duration_minutes": 60,
                "diagram_url": "/static/diagrams/mod3-basic-dc-circuit.svg",
                "learning_outcomes": (
                    "Identify digital multimeter controls and probe jacks; Select DC Voltage (V⎓), Resistance (Ω), and Continuity modes correctly; "
                    "Measure a safe 12V training circuit and record readings accurately."
                ),
                "content": (
                    "A digital multimeter (DMM) lets technicians verify electrical state without guessing. Before touching any circuit, inspect the "
                    "probe leads for exposed metal or cracked insulation. Plug the black probe into COM and the red probe into the V/Ω jack "
                    "(never leave the red probe in an Ampere/10A socket when checking voltage!).\n\n"
                    "• DC Voltage Mode (V⎓, e.g. 20V range): Used on powered 12V circuits with probes placed in PARALLEL across two points (e.g. battery + and -).\n"
                    "• Resistance (Ω) & Continuity Beep Mode: Used ONLY on powered-OFF, disconnected components or fuses! Measuring Ω or continuity on a live "
                    "circuit damages the meter and gives false readings.\n\n"
                    "Always practise first on approved 12V training circuits and record exact readings with units (V or Ω) on your inspection sheet."
                ),
                "procedures": [
                    "Inspect meter casing and probe lead insulation; confirm black lead is in COM and red lead is in V/Ω.",
                    "Confirm the circuit under test is an approved 12V training circuit (never live EV high voltage).",
                    "To measure DC voltage: select DC Volts (20V range), touch red to positive and black to negative/ground, read steady value with unit (V).",
                    "To check a removed fuse or isolated wire for continuity/resistance: confirm power is OFF, select Continuity/Ω, verify meter beeps/reads near zero when probes touch together, then test the isolated part.",
                    "Switch the multimeter dial to OFF when finished and store leads neatly without sharp kinks.",
                ],
                "examples": (
                    "Example: Testing a removed blade fuse on the bench with Continuity mode gives a steady beep for an intact link and 'OL' (open loop) for a blown fuse."
                ),
                "common_mistakes": (
                    "Leaving the dial on Resistance (Ω) or Current (A) and probing across a live 12V battery; forgetting to return the red lead from the 10A jack; "
                    "recording numbers without units."
                ),
                "safety_notes": (
                    "NEVER measure resistance (Ω) or continuity on an energised circuit. Beginners must practise only on safe low-voltage training circuits under trainer supervision."
                ),
                "summary": (
                    "Check probes and jacks first, use DC Volts for live low-voltage checks, use Ohms/Continuity only on de-energised parts, and record readings with units."
                ),
                "knowledge_checks": [
                    {
                        "q": "Which multimeter setting must ONLY be used when the circuit is switched OFF and isolated?",
                        "options": ["DC Voltage (V)", "Resistance (Ω) / Continuity", "Display backlight"],
                        "answer": "Resistance (Ω) / Continuity",
                    },
                    {
                        "q": "True or False: Leaving the red probe in the 10A current jack while checking battery voltage is safe.",
                        "options": ["True", "False"],
                        "answer": "False",
                    },
                ],
            },
        ],
    },
    {
        "code": "MOD-04",
        "title": "EV Systems and Safety",
        "description": (
            "Proposed introductory module explaining electric two-wheeler architecture, traction battery packs, "
            "Battery Management Systems (BMS), motors, controllers, charging inspection, and strict beginner "
            "high-voltage safety and escalation boundaries."
        ),
        "learning_objectives": (
            "Identify major EV components; Explain the purpose of a BMS; Understand the basic function of an "
            "electric motor and controller; Recognise charging-system components; Identify high-voltage hazards; "
            "Know when to stop work and refer a fault to a qualified specialist."
        ),
        "planned_hours": 12.0,
        "learn_hours": 4.5,
        "practise_hours": 5.5,
        "prove_hours": 2.0,
        "topics": [
            "EV architecture and power flow",
            "Battery packs, cells, modules and BMS",
            "Charging systems and charger visual inspection",
            "Hub and mid-drive motors (BLDC/PMSM) and controllers",
            "DC-DC converter and power electronics overview",
            "High-voltage hazard awareness and beginner work boundaries",
        ],
        "practical_activities": [
            "Label major EV components on diagrams",
            "Identify visible EV components on an approved de-energised display vehicle",
            "Match EV components to their workshop functions",
            "Inspect a disconnected EV charger visually for damage",
            "Recognise high-voltage warning labels and orange cabling",
            "Complete simulated EV hazard and escalation scenarios",
            "Classify tasks as beginner-safe vs specialist-referral required",
        ],
        "assessment_evidence": [
            "Module 4 EV component-identification and safety quiz",
            "Component-to-function matching exercise",
            "EV hazard-recognition assessment",
            "Trainer-observed safe visual EV identification check",
        ],
        "safety_notes": (
            "CRITICAL: This introductory module builds awareness and non-invasive identification skills only—it does NOT "
            "qualify learners as high-voltage EV technicians."
        ),
        "safety_restrictions": (
            "CRITICAL SAFETY RESTRICTIONS: Beginners must NEVER open sealed traction battery packs, touch exposed "
            "high-voltage conductors, disconnect orange/high-voltage connectors, perform live high-voltage measurements, "
            "or attempt internal battery, controller, or motor repairs. Specialist demonstrations require appropriately "
            "qualified and authorised personnel. Use diagrams, videos, and simulations when specialist equipment is unavailable."
        ),
        "lessons": [
            {
                "title": "EV Architecture and Component Identification",
                "duration_minutes": 60,
                "diagram_url": "/static/diagrams/mod4-ev-architecture.svg",
                "learning_outcomes": (
                    "Compare petrol vs electric two-wheeler powertrains; Identify traction battery, BMS, motor controller, "
                    "electric motor, DC-DC converter, and charging port visually on diagrams or display vehicles."
                ),
                "content": (
                    "An electric two-wheeler replaces the petrol tank, carburettor/injector, engine, and exhaust with an electric "
                    "powertrain. While mechanical chassis parts (tyres, brakes, suspension, steering, frame) remain very similar, "
                    "propulsion comes from electrical energy stored in a traction battery.\n\n"
                    "Major EV subsystems and power flow:\n"
                    "1. Charging Port & Charger: Supplies controlled DC charging power from AC mains into the battery pack.\n"
                    "2. Traction Battery Pack & BMS: Stores electrical energy and monitors cell safety.\n"
                    "3. Motor Controller: Receives rider throttle input and regulates power sent to the motor.\n"
                    "4. Electric Motor: Converts electrical power into mechanical wheel rotation.\n"
                    "5. DC-DC Converter: Steps down traction battery voltage to 12V (or low voltage) for lights, horn, and dashboard.\n\n"
                    "Note that voltage levels, pack layouts, and connector designs are MODEL-DEPENDENT."
                ),
                "procedures": [
                    "Confirm the display EV is switched OFF, key/fob removed, and external charger unplugged.",
                    "Use a non-conductive pointer or visual inspection only—do not touch orange cables or open sealed covers.",
                    "Locate the charging port, traction battery housing, controller area, drive motor, and 12V auxiliary system.",
                    "Trace the conceptual energy path: Charger -> Traction Battery -> Controller -> Motor (plus DC-DC -> 12V accessories).",
                ],
                "examples": (
                    "Example: If an EV's headlight and horn work (powered via DC-DC converter) but the wheel does not turn when twisted, "
                    "mechanical side-stand/brake interlocks or controller status—not a missing battery—may be involved."
                ),
                "common_mistakes": (
                    "Treating an EV traction battery like a simple 12V lead-acid battery; pulling or probing unknown orange cables; "
                    "assuming all EV models place the controller and DC-DC converter in the same location."
                ),
                "safety_notes": (
                    "VISUAL IDENTIFICATION ONLY. Keep hands off orange high-voltage wiring and sealed traction enclosures."
                ),
                "summary": (
                    "EV two-wheelers use a charging port, traction battery + BMS, controller, electric motor, and DC-DC converter. "
                    "Component layouts are model-dependent and beginners perform visual identification only."
                ),
                "knowledge_checks": [
                    {
                        "q": "Which EV component steps down traction battery voltage to power 12V lights, horn, and display?",
                        "options": ["Hub motor", "DC-DC converter", "Tyre valve"],
                        "answer": "DC-DC converter",
                    },
                    {
                        "q": "True or False: Beginners may unplug orange EV connectors during visual component identification.",
                        "options": ["True", "False"],
                        "answer": "False",
                    },
                ],
            },
            {
                "title": "Battery Packs, BMS and Charging",
                "duration_minutes": 60,
                "diagram_url": "/static/diagrams/mod4-ev-architecture.svg",
                "learning_outcomes": (
                    "Explain cells, modules, battery pack structure, and capacity basics; Describe BMS protection roles "
                    "(cell, temperature, over-current); Visually inspect a disconnected charger safely."
                ),
                "content": (
                    "An EV traction battery pack contains many individual rechargeable cells grouped into modules inside a sealed, "
                    "impact-protected enclosure. Pack capacity (often stated in Ah or kWh, model-dependent) determines energy storage and range.\n\n"
                    "Inside or paired with the pack is the Battery Management System (BMS)—the electronic safety guardian. The BMS monitors "
                    "individual cell voltages, balances cells, tracks pack temperatures, limits over-current draw, and cuts off power if an "
                    "unsafe fault occurs. For charging, an external or on-board charger converts AC mains into the controlled DC voltage/current "
                    "required by that specific pack.\n\n"
                    "Beginners may perform non-invasive visual checks on a DISCONNECTED charger: look for frayed mains cords, cracked plugs, "
                    "bent or burnt connector pins, and blocked cooling fans. Never use a damaged charger or non-approved extension cord."
                ),
                "procedures": [
                    "Ensure the charger is completely unplugged from both the wall socket and the EV before inspection.",
                    "Inspect the mains plug, power cord insulation, charger casing, vents, and vehicle connector pins visually.",
                    "Inspect the EV's charging socket flap for dirt, moisture, or scorch marks without inserting metal objects.",
                    "Report any scorched pins, cracked housing, unusual smell, or battery warning indicator immediately to the trainer.",
                ],
                "examples": (
                    "Example: Darkening or melted plastic around a charger plug pin indicates poor contact and overheating—tag the charger "
                    "out of service and report to the trainer instead of plugging it in."
                ),
                "common_mistakes": (
                    "Spraying water near the charging port when washing an EV; using a mismatched charger from another EV model; "
                    "attempting to open a sealed battery pack to inspect cells."
                ),
                "safety_notes": (
                    "NEVER open a sealed traction battery pack or attempt internal cell repairs. Thermal runaway and high-voltage shock "
                    "pose severe life-safety hazards requiring specialist facilities and authorisation."
                ),
                "summary": (
                    "Cells form modules inside a sealed pack protected by the BMS (voltage, temperature, current). Beginners only inspect "
                    "disconnected chargers and external ports visually."
                ),
                "knowledge_checks": [
                    {
                        "q": "What are the key protection functions of a Battery Management System (BMS)?",
                        "options": ["Monitoring cell voltage, temperature, and over-current limits", "Adjusting tyre air pressure", "Lubricating brake pads"],
                        "answer": "Monitoring cell voltage, temperature, and over-current limits",
                    },
                    {
                        "q": "True or False: It is safe to plug in a charger with slightly scorched connector pins if it still clicks in.",
                        "options": ["True", "False"],
                        "answer": "False",
                    },
                ],
            },
            {
                "title": "Motors, Controllers and Power Electronics",
                "duration_minutes": 60,
                "diagram_url": "/static/diagrams/mod4-ev-architecture.svg",
                "learning_outcomes": (
                    "Distinguish hub motors from mid-drive motors; Understand BLDC and PMSM introductions, throttle signal, "
                    "controller power conversion, and regenerative braking; Spot visible motor/controller warning signs."
                ),
                "content": (
                    "Electric two-wheelers commonly use either a hub motor (built directly inside the rear wheel) or a mid-drive motor "
                    "(mounted near the frame driving the rear wheel via belt or chain). Two widely used brushless designs are BLDC "
                    "(Brushless DC) and PMSM (Permanent Magnet Synchronous Motor), both offering high efficiency and low mechanical wear.\n\n"
                    "The motor controller is the power-electronics unit linking the battery and motor. When the rider twists the throttle, "
                    "sensors send a low-voltage signal to the controller, which switches and shapes electrical power to control motor speed "
                    "and torque smoothly. Many EVs also use regenerative braking, where slowing down turns the motor briefly into a generator "
                    "to recover energy back toward the battery (if allowed by the BMS). Visible warning signs include melted cable sleeves, "
                    "burnt smell, loose motor phase mounts, or dashboard fault icons—which beginners must report rather than dismantle."
                ),
                "procedures": [
                    "Confirm the EV is OFF and safely supported before inspecting external motor and drive areas.",
                    "Identify whether a training EV uses a rear hub motor or a frame-mounted mid-drive motor with belt/chain.",
                    "Locate the external motor controller finned heatsink housing and trace low-voltage vs thicker phase cables visually.",
                    "Inspect externally for physical damage, loose wheel axle hardware, or blocked cooling airflow; report any visible fault to the trainer.",
                ],
                "examples": (
                    "Example: A hub motor eliminates the drive chain, whereas a mid-drive motor uses a belt or chain—knowing which type is fitted "
                    "helps you understand wheel removal restrictions and routine visual checks."
                ),
                "common_mistakes": (
                    "Twisting the throttle while an EV is parked on a side stand or before trainer clearance; touching hot motor/controller "
                    "heatsinks; attempting to open controller housings without authorisation."
                ),
                "safety_notes": (
                    "Ensure any powered wheel check is performed ONLY by or under direct supervision of an authorised trainer with the drive "
                    "wheel securely elevated and clear of hands and clothing. Beginners must never repair motors or controllers."
                ),
                "summary": (
                    "Controllers translate throttle signals into controlled power for hub or mid-drive (BLDC/PMSM) motors and manage "
                    "regenerative braking. Beginners identify subsystems and report visible faults to specialists."
                ),
                "knowledge_checks": [
                    {
                        "q": "Which EV component converts rider throttle input into regulated electrical power for the motor?",
                        "options": ["Motor controller", "Side-stand spring", "Brake fluid reservoir"],
                        "answer": "Motor controller",
                    },
                    {
                        "q": "True or False: Beginners may open a motor controller housing to inspect internal power electronics.",
                        "options": ["True", "False"],
                        "answer": "False",
                    },
                ],
            },
            {
                "title": "EV Hazard Awareness and Safe Work Boundaries",
                "duration_minutes": 75,
                "diagram_url": "/static/diagrams/mod4-ev-architecture.svg",
                "learning_outcomes": (
                    "Recognise orange HV cables, warning decals, and physical battery damage hazards; Understand isolation "
                    "and lockout/tagout concepts; Decide correctly when to stop and escalate to a specialist."
                ),
                "content": (
                    "Working around electric two-wheelers requires strict respect for voltage boundaries. High-voltage / traction power "
                    "cables are commonly wrapped in bright orange sheathing where applicable, and battery/controller enclosures carry lightning-bolt "
                    "or high-voltage warning decals. Danger signs requiring immediate stop-work and evacuation/escalation include: a crushed, "
                    "punctured, swollen, or leaking battery enclosure; a hissing sound, smoke, or sweet chemical smell; or exposed/nicked orange cables.\n\n"
                    "Qualified EV technicians follow formal isolation and lockout/tagout (LOTO) procedures (powering down, removing service plugs, "
                    "locking out energisation, and verifying zero voltage with approved CAT-rated instruments and insulated Class 0/00 PPE). "
                    "As a beginner trainee in a 60-hour introductory programme, your boundary is crystal clear: perform ONLY non-invasive external "
                    "visual checks, never touch or open HV components, and escalate every HV fault to an authorised specialist."
                ),
                "procedures": [
                    "Place safety cones/barrier tape around the EV bay if instructed and confirm charger is disconnected.",
                    "Walk around the EV without touching orange cables: note warning labels, enclosure condition, and cable routing.",
                    "Check for battery hazard indicators (swelling, denting, fluid, scorch marks, odour, or dash HV warning light).",
                    "If any hazard or HV fault is observed, STOP immediately, keep clear, secure the bay, and notify the supervising trainer/specialist.",
                    "For simulated scenarios, classify each requested job clearly as 'Beginner-Safe Visual/Mechanical' or 'Specialist Escalation Required'.",
                ],
                "examples": (
                    "Example: Checking tyre pressure on an EV with an intact battery casing is beginner-safe under supervision; "
                    "investigating an intermittent orange cable fault or swollen battery pack MUST be stopped and escalated to an authorised specialist."
                ),
                "common_mistakes": (
                    "Assuming an EV is completely safe just because the motor is quiet; probing an orange connector with a standard 12V "
                    "multimeter; attempting to wash a damaged battery enclosure with water."
                ),
                "safety_notes": (
                    "NEVER open traction packs, disconnect HV plugs, or measure live HV circuits. If a battery shows smoke, heat, swelling, "
                    "or hissing, move back immediately and alert the supervising trainer."
                ),
                "summary": (
                    "Know orange cabling, warning decals, damage signs, and lockout/tagout awareness. Beginners never cross the HV boundary "
                    "and immediately escalate HV faults to authorised specialists."
                ),
                "knowledge_checks": [
                    {
                        "q": "What should a beginner trainee do if they notice a dented, swollen, or hissing EV traction battery?",
                        "options": ["Open the cover to check inside", "Stop work immediately, keep clear, and alert the trainer/specialist", "Pour cold water over it"],
                        "answer": "Stop work immediately, keep clear, and alert the trainer/specialist",
                    },
                    {
                        "q": "True or False: Completing Module 4 qualifies a trainee to perform independent high-voltage EV battery repairs.",
                        "options": ["True", "False"],
                        "answer": "False",
                    },
                ],
            },
        ],
    },
    {
        "code": "MOD-05",
        "title": "Supervised Practical Tasks and Basic Diagnostics",
        "description": (
            "Proposed practical integration module connecting digital lessons to supervised workshop bay tasks: "
            "structured routine inspection, wheel and tyre service principles, and symptom-to-check fault identification."
        ),
        "learning_objectives": (
            "Follow work instructions; Prepare a workstation; Perform selected routine inspection tasks; "
            "Use tools correctly; Identify basic symptoms; Record observations; Refer complex work to senior technicians."
        ),
        "planned_hours": 12.0,
        "learn_hours": 1.5,
        "practise_hours": 8.5,
        "prove_hours": 2.0,
        "topics": [
            "Structured vehicle intake and routine inspection",
            "Wheel, axle, spacer and torque principles",
            "Symptom vs root cause fault identification",
            "Non-invasive visual and interlock checks",
            "Recording observations and escalating complex faults",
        ],
        "practical_activities": [
            "Complete a pre-service walk-around inspection",
            "Measure cold tyre pressure under supervision",
            "Inspect engine oil level safely",
            "Perform visual drum/disc brake inspection",
            "Identify accessible 12V electrical components",
            "Complete an inspection job card accurately",
            "Work through simulated basic fault scenarios",
        ],
        "assessment_evidence": [
            "Individual practical task checklists",
            "Tool-selection and handling observation",
            "Completed routine inspection job card",
            "Trainer feedback and reassessment record where required",
        ],
        "safety_notes": (
            "Every bay activity requires trainer supervision and a clean workstation. "
            "Verify vehicle stand stability before beginning any inspection."
        ),
        "safety_restrictions": (
            "SAFETY RESTRICTIONS: All workshop activities require trainer supervision. Wheel removal, refitting, "
            "oil changing, brake adjustment, and electrical testing require approved equipment and trainer approval. "
            "The trainer MUST verify all safety-critical items (axle torque, brake operation, stand/fastener security) before vehicle release."
        ),
        "lessons": [
            {
                "title": "Structured Routine Inspection",
                "duration_minutes": 60,
                "diagram_url": "/static/diagrams/mod5-inspection-flow.svg",
                "learning_outcomes": (
                    "Execute a repeatable intake walk-around covering controls, lights, tyres, brakes, fluids, leaks, "
                    "and fasteners, and record findings accurately on a job card."
                ),
                "content": (
                    "A structured routine inspection prevents missed safety faults by following the same logical sequence on every "
                    "two-wheeler—front-to-rear or top-to-bottom. Before touching tools, review the intake job card and confirm whether the "
                    "vehicle is petrol or electric.\n\n"
                    "Standard inspection sequence:\n"
                    "1. Stand stability & intake damage check (mirrors, body panels, leaks under vehicle).\n"
                    "2. Controls: throttle free return, clutch/brake lever smoothness, steering head play.\n"
                    "3. Lights & signals: headlamp, tail/brake lamp (front and rear switches), indicators, horn.\n"
                    "4. Tyres & wheels: tread, sidewalls, valve caps, cold pressure check.\n"
                    "5. Brakes: lever/pedal free play, pad/shoe indicators, hydraulic sight glass & hoses.\n"
                    "6. Fluids, drive & fasteners: engine oil (petrol), coolant if fitted, drive chain slack, visible loose bolts."
                ),
                "procedures": [
                    "Prepare workstation, wear PPE, and stabilise the two-wheeler on a level centre stand.",
                    "Record vehicle ID/type and read any reported rider complaint on the job card.",
                    "Inspect controls, switches, lights, indicators, and horn systematically.",
                    "Inspect front wheel/tyre/brake, then engine/battery zone (without opening sealed covers), then rear wheel/tyre/brake/chain.",
                    "Write every Pass / Attention item clearly on the inspection sheet and review with the trainer.",
                ],
                "examples": (
                    "Example: Checking both the front brake lever switch AND the rear brake pedal switch ensures the rear brake light "
                    "triggers from either control—a common safety check missed when rushing."
                ),
                "common_mistakes": (
                    "Jumping randomly around the vehicle and skipping items; ticking 'OK' on a checklist without actually looking; "
                    "forgetting to check rear brake light activation from both front and rear levers."
                ),
                "safety_notes": (
                    "Never test steering play or wheel spin unless the vehicle is securely supported and approved by the trainer."
                ),
                "summary": (
                    "Follow a fixed inspection order (stand -> controls -> lights -> tyres -> brakes -> fluids -> fasteners) and "
                    "record objective observations on the job card."
                ),
                "knowledge_checks": [
                    {
                        "q": "Why should a technician follow a fixed front-to-rear or structured inspection sequence?",
                        "options": ["To avoid skipping safety-critical checks", "To finish without using a checklist", "To avoid checking the rear tyre"],
                        "answer": "To avoid skipping safety-critical checks",
                    },
                    {
                        "q": "True or False: A routine inspection should record actual observed condition rather than ticking 'OK' from habit.",
                        "options": ["True", "False"],
                        "answer": "True",
                    },
                ],
            },
            {
                "title": "Wheel and Tyre Service Principles",
                "duration_minutes": 75,
                "diagram_url": "/static/diagrams/mod5-inspection-flow.svg",
                "learning_outcomes": (
                    "Identify wheel, axle, spacer, and brake interface parts; Explain alignment and model-dependent torque "
                    "verification; Understand why wheel refitting requires mandatory trainer safety sign-off."
                ),
                "content": (
                    "Wheel removal and refitting is an intermediate supervised task that involves critical safety parts: wheel rim, "
                    "tyre, wheel bearings, dust seals, axle shaft, wheel spacers (left/right lengths often differ!), brake drum/disc, "
                    "and chain adjusters (on chain-drive motorcycles).\n\n"
                    "If a spacer is placed on the wrong side, or if an axle nut is left under-tightened or over-tightened, the wheel "
                    "can bind, misalign, or come loose while riding. Therefore, beginners learn the principles—laying out spacers in exact "
                    "order, checking alignment marks, looking up the MODEL-DEPENDENT axle torque value in the service manual, and pumping "
                    "the brake lever after refitting pads/callipers—and perform any wheel removal/refitting ONLY with approved stands, "
                    "torque wrenches, and direct trainer verification before vehicle release."
                ),
                "procedures": [
                    "Verify the vehicle is supported on an approved centre/paddock stand with wheel chocks so it cannot tip.",
                    "Inspect axle, castle/lock nut, cotter pin (if fitted), spacers, and chain-adjuster marks before loosening.",
                    "Lay out removed spacers and washers in left-to-right order on a clean tray.",
                    "Clean and inspect axle shaft and spacer contact faces; align wheel and brake disc/drum cleanly during refitting.",
                    "Tighten axle nut using a calibrated torque wrench to the exact model-dependent manual value with trainer verification, then pump brake lever/pedal to confirm firm engagement.",
                ],
                "examples": (
                    "Example: If the rear wheel is refitted slightly crooked on a chain-driven motorcycle, chain wear accelerates and handling suffers—using "
                    "the swingarm alignment marks equally on both sides prevents misalignment."
                ),
                "common_mistakes": (
                    "Swapping left and right wheel spacers; forgetting to pump a hydraulic brake lever after refitting a wheel; "
                    "guessing axle nut tightness by feel instead of using the manual's model-dependent torque spec."
                ),
                "safety_notes": (
                    "CRITICAL: Wheel removal/refitting and axle torque tightening require approved equipment, trainer supervision, "
                    "and mandatory trainer sign-off on axle security and brake engagement before moving the vehicle."
                ),
                "summary": (
                    "Keep spacers in exact order, align the wheel cleanly, tighten to model-dependent manual torque, pump brakes, "
                    "and obtain mandatory trainer sign-off."
                ),
                "knowledge_checks": [
                    {
                        "q": "What must be checked immediately after refitting a disc-brake wheel before rolling the vehicle?",
                        "options": ["Pump the brake lever/pedal to restore pad contact and verify trainer torque sign-off", "Honk the horn", "Remove the valve cap"],
                        "answer": "Pump the brake lever/pedal to restore pad contact and verify trainer torque sign-off",
                    },
                    {
                        "q": "True or False: Left and right wheel spacers are always identical and interchangeable.",
                        "options": ["True", "False"],
                        "answer": "False",
                    },
                ],
            },
            {
                "title": "Basic Symptom-to-Check Fault Identification",
                "duration_minutes": 75,
                "diagram_url": "/static/diagrams/mod5-inspection-flow.svg",
                "learning_outcomes": (
                    "Distinguish symptom from root cause; Apply safe non-invasive checks for no-start, weak lighting, "
                    "brake complaints, and loose connectors; Escalate complex or HV faults to senior technicians."
                ),
                "content": (
                    "A symptom is what the rider notices (for example, 'bike will not start' or 'headlight is dim'). The root cause is the "
                    "underlying defect (such as an engaged kill switch, blown fuse, loose battery terminal, or side-stand interlock). "
                    "Good technicians check simple, non-invasive basics first instead of dismantling parts blindly.\n\n"
                    "Safe beginner symptom-to-check flow:\n"
                    "• No-start / no-power: Check main ignition switch, engine kill switch, side-stand switch position, brake-lever start "
                    "interlock, fuel level (petrol) or state-of-charge indicator (EV), fuse box, and 12V terminal tightness.\n"
                    "• Weak lighting: Check 12V battery condition, bulb filament, loose coupler, or corroded ground point.\n"
                    "• Brake noise / poor feel: Perform visual pad/drum check, cable smoothness, and fluid sight-glass check.\n\n"
                    "If the basic check does not reveal a safe, obvious fix—or if it involves internal engine faults, fuel injection, ABS, "
                    "or EV high-voltage systems—record your observations clearly and refer the job to the trainer or senior technician."
                ),
                "procedures": [
                    "Read and clarify the reported symptom on the job card without assuming the cause.",
                    "Confirm safe bay setup, PPE, and vehicle type (Petrol vs EV).",
                    "Perform non-invasive interlock and visual checks first (switches, side-stand, visible fuses, loose couplers, fluids, brakes).",
                    "If approved by trainer, take safe 12V low-voltage readings and record them alongside expected normal conditions.",
                    "Summarise observed symptoms, checks performed, and escalation recommendation for the senior technician.",
                ],
                "examples": (
                    "Example: A scooter that cranks nothing at all when pressing the starter may simply have an unengaged brake-lever "
                    "start switch or blown starter fuse—checking interlocks takes 30 seconds without removing a single body panel."
                ),
                "common_mistakes": (
                    "Replacing expensive parts before checking switches and fuses; bypassing a side-stand safety switch; "
                    "attempting to probe live EV high-voltage cables during a no-ready fault."
                ),
                "safety_notes": (
                    "Do not bypass safety interlocks or dismantle sealed assemblies. Escalate complex engine, ECU, ABS, and all EV HV faults."
                ),
                "summary": (
                    "Separate symptom from root cause, start with safe non-invasive visual and interlock checks, log findings clearly, "
                    "and refer complex faults to senior technicians."
                ),
                "knowledge_checks": [
                    {
                        "q": "Which of the following is a 'symptom' rather than a verified 'root cause'?",
                        "options": ["Loose negative battery clamp", "Blown 10A horn fuse", "Headlamp does not turn on"],
                        "answer": "Headlamp does not turn on",
                    },
                    {
                        "q": "True or False: Bypassing a faulty side-stand safety switch permanently is an acceptable workshop repair.",
                        "options": ["True", "False"],
                        "answer": "False",
                    },
                ],
            },
        ],
    },
    {
        "code": "MOD-06",
        "title": "Workplace Readiness and Final Assessment",
        "description": (
            "Proposed readiness module preparing trainees for workshop documentation (job cards), "
            "professional customer and supervisor communication, basic spreadsheets, short presentations, "
            "status emails, and final supervised practical evaluation."
        ),
        "learning_objectives": (
            "Communicate professionally; Understand customer complaints; Complete a job card; "
            "Maintain simple service records; Use basic spreadsheets; Prepare a short presentation; "
            "Write a professional email; Demonstrate selected practical skills."
        ),
        "planned_hours": 6.0,
        "learn_hours": 1.5,
        "practise_hours": 3.0,
        "prove_hours": 1.5,
        "topics": [
            "Job cards and service documentation",
            "Customer interaction and workplace communication",
            "Basic spreadsheets and service records",
            "Short technical presentations",
            "Professional email communication and etiquette",
            "Final supervised practical readiness",
        ],
        "practical_activities": [
            "Complete a sample workshop job card using fictional data",
            "Role-play polite customer intake and explanation",
            "Enter service records into a spreadsheet with basic totals",
            "Prepare and deliver a short 3-minute presentation on a practical task",
            "Write a clear professional email reporting a workshop issue",
            "Complete final supervised practical assessment",
        ],
        "assessment_evidence": [
            "Completed sample job card",
            "Service-record spreadsheet exercise",
            "Short task presentation",
            "Professional email-writing activity",
            "Final supervised practical competency record",
        ],
        "safety_notes": (
            "Use fictional customer details in all training exercises. Never include identifiable personal data or "
            "customer vehicle number plates in training photos."
        ),
        "safety_restrictions": (
            "PROGRAMME BOUNDARY: Completing this 60-hour introductory programme prepares trainees for supervised "
            "entry-level workshop participation. It does NOT certify an independent master mechanic or authorise unsupervised EV HV work."
        ),
        "lessons": [
            {
                "title": "Job Cards and Service Documentation",
                "duration_minutes": 45,
                "diagram_url": "/static/diagrams/mod6-jobcard-workflow.svg",
                "learning_outcomes": (
                    "Identify all sections of a workshop job card; Record complaints, findings, parts, and remarks "
                    "accurately; Understand supervisor approval before vehicle handover."
                ),
                "content": (
                    "A job card is the official record linking the customer's concern, the technician's inspection, the work performed, "
                    "parts/consumables used, and supervisor sign-off. Clear documentation protects both the customer and the workshop.\n\n"
                    "Standard job-card sections include: Job Card ID & date; Vehicle model/type (use fictional training IDs in class); "
                    "Customer complaint in the rider's own words; Reported symptoms; Pre-service inspection findings; Approved work performed; "
                    "Consumables/parts used; Technician safety remarks; and Supervisor final inspection approval. Write clearly, avoid unclear "
                    "slang or abbreviations, and never mark work as completed until the trainer/supervisor checks it."
                ),
                "procedures": [
                    "Enter date, vehicle model/training unit ID, and intake odometer/condition notes.",
                    "Write the reported complaint clearly (e.g. 'Rider reports squeak from front brake on light braking').",
                    "Record inspection findings objectively using check results (Pass / Needs Attention / Escalated).",
                    "List only work actually performed and parts/consumables actually used.",
                    "Add safety or follow-up remarks and submit to the supervising trainer for approval signature.",
                ],
                "examples": (
                    "Example: Instead of writing 'Brakes bad', write 'Front disc pad lining near wear groove; brake fluid sight glass full, "
                    "no hose leaks observed—referred to trainer for pad replacement approval'."
                ),
                "common_mistakes": (
                    "Signing off incomplete checks; using vague notes like 'checked okay'; forgetting to record parts/consumables used; "
                    "recording real customer phone numbers or plates in training practice files."
                ),
                "safety_notes": (
                    "Never hand back or sign off a vehicle without supervisor verification of safety-critical items. "
                    "Always use fictional customer data in training exercises."
                ),
                "summary": (
                    "Accurate job cards capture vehicle details, symptoms, findings, work done, consumables, remarks, and supervisor sign-off."
                ),
                "knowledge_checks": [
                    {
                        "q": "Which statement is best practice for writing inspection findings on a job card?",
                        "options": ["'Fixed stuff'", "'Front tyre tread above TWI; cold pressure matched manual spec'", "'All good maybe'"],
                        "answer": "'Front tyre tread above TWI; cold pressure matched manual spec'",
                    },
                    {
                        "q": "True or False: A trainee should sign off a job card as supervisor-approved once they finish wiping tools.",
                        "options": ["True", "False"],
                        "answer": "False",
                    },
                ],
            },
            {
                "title": "Customer Interaction and Workplace Communication",
                "duration_minutes": 45,
                "diagram_url": "/static/diagrams/mod6-jobcard-workflow.svg",
                "learning_outcomes": (
                    "Listen attentively and ask clarifying questions; Explain findings in simple, honest language; "
                    "Communicate clearly with supervisors and respect customer privacy."
                ),
                "content": (
                    "Technical skill works best alongside respectful, clear communication. When speaking with a rider (or in role-play), "
                    "greet them politely, listen without interrupting, and ask simple clarifying questions—such as 'Does the noise happen "
                    "when braking lightly or only on bumps?' or 'Did the issue start after rain?'.\n\n"
                    "When explaining findings, avoid heavy engineering jargon and never guess repairs, prices, or warranty outcomes without "
                    "supervisor approval. Inside the workshop, communicate promptly with teammates and supervisors—especially when you spot "
                    "a safety issue or need help lifting or checking a vehicle. Always protect customer privacy: never post customer vehicle "
                    "photos or details on personal social media."
                ),
                "procedures": [
                    "Greet the customer politely, maintain attentive posture, and listen fully to their complaint.",
                    "Repeat back the symptom in simple words to confirm you understood correctly.",
                    "Consult the trainer/supervisor before confirming any repair scope or timeline.",
                    "Explain completed checks plainly without jargon and highlight any trainer-approved safety reminders.",
                    "Keep all customer contact details confidential inside approved workshop records only.",
                ],
                "examples": (
                    "Example: Explaining 'Your rear tyre has a small nail and low pressure, so our senior technician will inspect whether it needs "
                    "repair or replacement' is clear, honest, and respectful."
                ),
                "common_mistakes": (
                    "Interrupting the customer; promising completion times without checking with the supervisor; using confusing technical "
                    "acronyms; sharing workshop photos containing identifiable customer plates."
                ),
                "safety_notes": (
                    "Customer privacy is mandatory: exclude identifiable personal information and number plates from training evidence photos."
                ),
                "summary": (
                    "Listen carefully, ask clear questions, explain in plain language, escalate estimates/approvals to supervisors, "
                    "and protect customer privacy."
                ),
                "knowledge_checks": [
                    {
                        "q": "What should you exclude when taking training evidence photos in a workshop?",
                        "options": ["The hand tool in use", "Identifiable customer personal details and number plates", "The clean workbench"],
                        "answer": "Identifiable customer personal details and number plates",
                    },
                    {
                        "q": "True or False: A junior trainee should promise repair costs or warranty coverage before checking with the supervisor.",
                        "options": ["True", "False"],
                        "answer": "False",
                    },
                ],
            },
            {
                "title": "Spreadsheets, Presentations and Email Communication",
                "duration_minutes": 60,
                "diagram_url": "/static/diagrams/mod6-jobcard-workflow.svg",
                "learning_outcomes": (
                    "Enter structured service tables in a spreadsheet with simple totals; Prepare a clear short presentation "
                    "on a workshop task; Write a polite, structured status or issue-reporting email."
                ),
                "content": (
                    "Modern service centres use digital tools alongside hand tools. In a spreadsheet, data is organised into labelled "
                    "columns (e.g. Date, Job Card ID, Vehicle Type, Task Performed, Duration Minutes, Status) and one record per row. "
                    "Simple formulas like SUM and AVERAGE help track total service jobs or workshop hours accurately.\n\n"
                    "Trainees should also practise two key workplace communication skills: (1) preparing a 3-slide/3-minute short presentation "
                    "summarising a practical task (Objective -> Tools & Safety -> Steps & Result), and (2) writing a concise professional email "
                    "to a supervisor or trainer with a clear Subject line, polite greeting, factual summary of the issue or job status, and sign-off."
                ),
                "procedures": [
                    "Open a spreadsheet and create clean column headers (Date, Job Card ID, Vehicle Type, Task, Minutes, Trainer, Status).",
                    "Enter fictional training service rows consistently (same date format, clean numeric minutes without text mixed in).",
                    "Add a simple SUM formula for total minutes and verify row counts.",
                    "Draft a 3-part short presentation (Task & PPE, Key Steps, Safety Check & Outcome) using bullet points.",
                    "Write a clear email with Subject, greeting, 3–4 factual lines describing a workshop issue/status, and your name/ID.",
                ],
                "examples": (
                    "Example Email Subject: 'Bay 2 Inspection Update – Missing Torque Wrench Calibration Tag (JC-DEMO-04)' followed by "
                    "a concise 3-line summary requesting trainer inspection."
                ),
                "common_mistakes": (
                    "Typing text like '45 mins' inside a numeric Minutes column (breaks SUM formulas); writing emails with no Subject line; "
                    "cramming whole paragraphs onto presentation slides instead of short bullets."
                ),
                "safety_notes": (
                    "Always double-check vehicle IDs, measurements, and safety status before sending an email or presenting service logs."
                ),
                "summary": (
                    "Clean spreadsheets use consistent rows/columns and numeric fields; short presentations stay clear and structured; "
                    "professional emails use a clear Subject, facts, and polite sign-off."
                ),
                "knowledge_checks": [
                    {
                        "q": "Why should you enter '45' instead of '45 mins' inside a spreadsheet's Duration (Minutes) column?",
                        "options": ["To allow SUM and AVERAGE formulas to calculate accurately", "Because spreadsheets do not allow headers", "To hide the units"],
                        "answer": "To allow SUM and AVERAGE formulas to calculate accurately",
                    },
                    {
                        "q": "True or False: Completing all 60 hours of this introductory platform makes a trainee a fully certified master technician.",
                        "options": ["True", "False"],
                        "answer": "False",
                    },
                ],
            },
        ],
    },
]


QUIZZES_SPEC: dict[str, dict[str, Any]] = {
    "MOD-01": {
        "title": "Module 1 Quiz: Workshop Foundations, Tools and Safety",
        "description": "Knowledge assessment only (70% pass mark). Passing this quiz never automatically grants practical task competency.",
        "passing_score": 70,
        "questions": [
            ("mcq", "Which footwear is mandatory inside an active two-wheeler workshop bay?", ["Open sandals", "Closed-toe safety shoes", "Running slippers", "Any casual shoe"], "Closed-toe safety shoes", "Closed-toe safety shoes protect feet against dropped tools, sharp parts, and vehicle stands."),
            ("mcq", "Which tool gives the safest grip on a tight six-sided bolt head?", ["Combination pliers", "Adjustable spanner", "6-point socket or ring spanner", "Flat screwdriver"], "6-point socket or ring spanner", "A 6-point socket or ring spanner contacts all six flats, reducing the risk of rounding the fastener."),
            ("tf", "A trainee may operate a bench grinder or vehicle lift independently as soon as they finish reading Module 1.", ["True", "False"], "False", "Powered machinery and lifts require specific trainer instruction and direct authorisation."),
            ("tf", "Metal rings and wristwatches should be removed before working near rotating parts or 12V batteries.", ["True", "False"], "True", "Metal jewellery can snag on moving parts or cause severe short-circuit burns across battery terminals."),
            ("mcq", "What is the correct first action if engine oil spills on the workshop floor?", ["Leave it until closing time", "Wash it into a drain with water", "Place a warning marker, contain with absorbent, and clean dry", "Cover it with cardboard and walk over it"], "Place a warning marker, contain with absorbent, and clean dry", "Spills cause immediate slip hazards and oil must never enter water drains."),
            ("mcq", "Where should hand tools be placed after completing a task and cleaning them?", ["Inside the nearest scooter storage box", "Back in their labelled positions on the tool shadow board", "On the floor beside the stand", "In a trainee's backpack"], "Back in their labelled positions on the tool shadow board", "Returning clean tools to the shadow board keeps the workshop organised and ready for the next bay."),
        ],
    },
    "MOD-02": {
        "title": "Module 2 Quiz: Petrol Two-Wheeler Servicing",
        "description": "Knowledge assessment only (70% pass mark). Passing this quiz never automatically grants practical task competency.",
        "passing_score": 70,
        "questions": [
            ("mcq", "In a four-stroke petrol engine, during which stroke does the spark plug ignite the compressed air-fuel mixture?", ["Intake stroke", "Compression stroke", "Power stroke", "Exhaust stroke"], "Power stroke", "Spark ignition initiates the Power stroke, pushing the piston down to turn the crankshaft."),
            ("mcq", "Where must a technician look up the correct engine oil grade and fill quantity for a petrol two-wheeler?", ["Guess from the colour of the bike", "Use the exact same oil for every model", "Check the vehicle's manufacturer service manual", "Ask another beginner"], "Check the vehicle's manufacturer service manual", "Oil viscosity, clutch standards, and fill capacities are model-dependent."),
            ("mcq", "When should tyre pressure be measured for an accurate comparison to manufacturer specifications?", ["Immediately after a fast highway ride", "When the tyres are cold", "While two riders sit on the seat", "Right after washing with hot water"], "When the tyres are cold", "Riding heats tyres and raises air pressure temporarily; specifications apply to cold tyres."),
            ("tf", "Every petrol two-wheeler uses the same universal tyre pressure in PSI.", ["True", "False"], "False", "Recommended tyre pressures are strictly model-dependent and differ between front/rear tyres and solo/pillion loads."),
            ("mcq", "Which safety rule applies when inspecting drum or disc brakes?", ["Blow brake dust off with compressed air", "Test hydraulic hoses for damp leaks and check pad/shoe wear indicators", "Touch the disc rotor immediately after heavy braking", "Skip checking brake lever free play"], "Test hydraulic hoses for damp leaks and check pad/shoe wear indicators", "Compressed air spreads hazardous brake dust; always inspect wear indicators, free play, fluid level, and leaks safely."),
            ("tf", "Used engine oil must be collected in a drain pan and stored in a sealed waste-oil drum rather than poured down drains.", ["True", "False"], "True", "Used engine oil is hazardous waste that must be contained and disposed of responsibly."),
        ],
    },
    "MOD-03": {
        "title": "Module 3 Quiz: Electrical Fundamentals",
        "description": "Knowledge assessment only (70% pass mark). Passing this quiz never automatically grants practical task competency.",
        "passing_score": 70,
        "questions": [
            ("mcq", "Which electrical quantity is measured in Volts (V) and acts like electrical pressure pushing charge through a circuit?", ["Resistance", "Voltage", "Current", "Insulation"], "Voltage", "Voltage (V) is the electrical potential/push; Current (A) is flow; Resistance (Ω) opposes flow."),
            ("mcq", "When disconnecting a 12V auxiliary battery under trainer supervision, which terminal is disconnected first?", ["Positive (+)", "Negative (-)", "Both together with one spanner", "Neither terminal"], "Negative (-)", "Disconnecting the negative terminal first prevents a spanner touching the metal frame from creating a short-circuit spark."),
            ("mcq", "If a 10A blade fuse keeps blowing repeatedly, what is the safe workshop action?", ["Install a 25A fuse instead", "Wrap the fuse in foil", "Inspect the circuit for a short or overload under supervision", "Remove the fuse completely"], "Inspect the circuit for a short or overload under supervision", "Bypassing or upsizing a fuse removes circuit protection and risks a wiring-harness fire."),
            ("tf", "You should set a multimeter to Resistance (Ohms) and measure across a live powered 12V circuit.", ["True", "False"], "False", "Resistance and continuity checks must ONLY be performed on powered-OFF, isolated circuits."),
            ("mcq", "Where should the black multimeter probe lead always be plugged for standard 12V voltage or resistance checks?", ["10A fused socket", "COM socket", "V/Ω socket", "Fuse box"], "COM socket", "Black goes in COM (common), and red goes in the V/Ω socket for voltage and resistance checks."),
            ("tf", "Damaged wire insulation rubbing against a metal frame can cause a short circuit and blow a fuse.", ["True", "False"], "True", "Intact insulation keeps conductors separated from the grounded metal frame."),
        ],
    },
    "MOD-04": {
        "title": "Module 4 Quiz: EV Systems and Safety",
        "description": "Knowledge assessment only (70% pass mark). Passing this quiz never qualifies a learner for live EV high-voltage work.",
        "passing_score": 70,
        "questions": [
            ("mcq", "What is the main safety role of a Battery Management System (BMS) in an electric two-wheeler?", ["Inflating tyres automatically", "Monitoring cell voltages, temperature, and protecting against over-current", "Adjusting chain slack", "Driving the rear brake drum"], "Monitoring cell voltages, temperature, and protecting against over-current", "The BMS safeguards pack health by monitoring cell balance, temperature, and current limits."),
            ("mcq", "Which component steps down traction battery voltage to power 12V lights, horn, and instrument display?", ["Motor controller", "DC-DC converter", "Hub motor", "Throttle grip"], "DC-DC converter", "The DC-DC converter provides regulated low-voltage 12V power from the traction pack."),
            ("mcq", "What do bright orange cables on an electric two-wheeler typically indicate?", ["Low-pressure fuel lines", "High-voltage / traction power wiring", "Speedometer cable", "Brake fluid hose"], "High-voltage / traction power wiring", "Orange sheathing is a standard visual warning for high-voltage traction circuits."),
            ("tf", "A beginner trainee may open a sealed EV traction battery pack to inspect cells if they wear nitrile gloves.", ["True", "False"], "False", "Beginners must NEVER open traction battery packs; nitrile gloves provide no high-voltage protection and internal pack work requires specialist authorisation."),
            ("mcq", "What should a trainee do if they spot a swollen, dented, or hissing EV traction battery enclosure?", ["Open the pack with a screwdriver", "Stop work immediately, keep clear, secure the bay, and notify the trainer/specialist", "Pour water directly onto the battery", "Test it with a standard 12V test lamp"], "Stop work immediately, keep clear, secure the bay, and notify the trainer/specialist", "Damaged traction batteries pose severe electrical and thermal hazards and must be escalated immediately."),
            ("tf", "Inspecting a completely unplugged EV charger cord and plug housing visually is safe for a trainee under supervision.", ["True", "False"], "True", "External visual inspection of a disconnected charger checks for cord damage or scorched pins without live exposure."),
        ],
    },
    "MOD-05": {
        "title": "Module 5 Quiz: Supervised Practical Tasks and Basic Diagnostics",
        "description": "Knowledge assessment only (70% pass mark). Practical competency requires trainer checklist sign-off.",
        "passing_score": 70,
        "questions": [
            ("mcq", "Why should a technician follow a structured sequence (controls -> lights -> tyres -> brakes -> fluids) during routine inspection?", ["To skip checking brakes", "To avoid missing safety-critical items", "To avoid writing a job card", "To work without a stand"], "To avoid missing safety-critical items", "A fixed walk-around sequence ensures consistent, complete safety checks on every vehicle."),
            ("tf", "After refitting a two-wheeler wheel, the trainer must verify axle torque and the brake lever/pedal must be pumped before moving the vehicle.", ["True", "False"], "True", "Axle security and hydraulic/mechanical brake engagement are safety-critical verification steps."),
            ("mcq", "Which of the following is a reported 'symptom' rather than a verified 'root cause'?", ["Corroded 12V negative terminal clamp", "Blown 10A headlamp fuse", "Vehicle will not start when starter button is pressed", "Pinched wire at steering stem"], "Vehicle will not start when starter button is pressed", "A symptom is what the rider observes; root cause is the underlying defect confirmed by inspection."),
            ("mcq", "When diagnosing a two-wheeler that has no power when switched on, what is the best first check?", ["Replace the motor immediately", "Check main switch, kill switch, side-stand interlock, battery connections, and fuses safely", "Cut the wiring harness open", "Bypass the side-stand switch"], "Check main switch, kill switch, side-stand interlock, battery connections, and fuses safely", "Always begin with non-invasive interlock, switch, fuse, and low-voltage connection checks."),
            ("tf", "Left and right wheel spacers can be swapped during wheel refitting as long as the axle nut fits.", ["True", "False"], "False", "Spacers often differ in length; swapping them causes wheel binding, brake misalignment, and unsafe operation."),
            ("mcq", "What should a beginner trainee do if basic visual checks reveal an internal engine fault or EV high-voltage warning?", ["Dismantle the engine or battery pack", "Document observations on the job card and refer to the supervising trainer/senior technician", "Clear the warning and release the bike", "Guess a replacement part"], "Document observations on the job card and refer to the supervising trainer/senior technician", "Complex mechanical and all HV EV faults must be escalated to qualified senior staff."),
        ],
    },
    "MOD-06": {
        "title": "Module 6 Quiz: Workplace Readiness and Final Assessment",
        "description": "Knowledge assessment only (70% pass mark). Completing the 60-hour programme does not confer independent certification.",
        "passing_score": 70,
        "questions": [
            ("mcq", "Which information belongs on an accurate workshop job card?", ["Vehicle details, reported symptom, inspection findings, work performed, parts, and supervisor approval", "Only the trainee's nickname", "Unverified guesses about customer fault", "Personal customer bank details"], "Vehicle details, reported symptom, inspection findings, work performed, parts, and supervisor approval", "Complete job cards record facts from intake through supervisor sign-off."),
            ("mcq", "What should be kept OUT of workshop training evidence photographs?", ["The tool being demonstrated", "Identifiable customer personal details and vehicle number plates", "The clean workstation", "Gauge dial readings"], "Identifiable customer personal details and vehicle number plates", "Protecting customer privacy is mandatory in all training photographs."),
            ("mcq", "Why should duration values in a service-record spreadsheet be entered as plain numbers (e.g. 45) rather than '45 mins'?", ["So spreadsheet formulas like SUM and AVERAGE calculate accurately", "Because spreadsheets cannot display column titles", "To make the table shorter", "To hide units from the trainer"], "So spreadsheet formulas like SUM and AVERAGE calculate accurately", "Mixing text into numeric cells prevents spreadsheet calculations."),
            ("tf", "A trainee should explain findings to a customer in simple, honest language without guessing repair costs without supervisor approval.", ["True", "False"], "True", "Clear plain-language explanations build trust, and estimates/approvals belong with the supervisor."),
            ("mcq", "Which element makes a workshop status email professional and useful to a supervisor?", ["No subject line and one slang word", "Clear Subject line, vehicle/job ID, concise factual summary, and polite sign-off", "Attaching 20 unrelated selfies", "Sending guesses without checking the job card"], "Clear Subject line, vehicle/job ID, concise factual summary, and polite sign-off", "Clear subject lines and factual summaries let supervisors act quickly."),
            ("tf", "Completing all 60 hours of SparkL modules and quizzes automatically certifies a learner as an independent two-wheeler mechanic.", ["True", "False"], "False", "SparkL supports a 60-hour introductory supervised programme; quizzes never confer practical competency or industry certification."),
        ],
    },
}


STANDARD_ASSESSMENT_CRITERIA: list[tuple[str, int, int]] = [
    ("Wears required PPE and follows workshop safety rules", 1, 1),
    ("Follows task-specific safety precautions and supervision boundaries", 1, 1),
    ("Correctly identifies components or hazards", 0, 1),
    ("Selects appropriate tools and equipment", 0, 1),
    ("Handles tools and instruments correctly without damage", 0, 1),
    ("Follows the step-by-step procedure accurately", 0, 1),
    ("Completes the task accurately against vehicle manual or checklist", 0, 1),
    ("Maintains workstation housekeeping and returns tools", 0, 1),
    ("Follows trainer instructions and reports findings clearly", 0, 1),
    ("Explains reasoning or customer summary clearly (optional)", 0, 0),
]


# Note: existing_pk preserves FK links from existing demo practice_attempts/assessments/photos!
PRACTICAL_TASKS_SPEC: list[dict[str, Any]] = [
    {
        "existing_pk": 4,
        "task_id": "PT-01",
        "module_code": "MOD-01",
        "title": "Identify workshop tools and PPE",
        "category": "Workshop Foundations",
        "vehicle_type": "General",
        "difficulty_level": "Beginner",
        "description": "Identify common two-wheeler hand tools, measuring gauges, and task-appropriate PPE items, and explain their safe use and limitations.",
        "learning_objectives": "Accurately name and select metric spanners, 6-point sockets, screwdrivers, pliers, torque wrench, feeler gauge, tyre gauge, multimeter, and core PPE.",
        "tools_equipment": "Tool shadow board or kit (open-end/ring spanners, socket set, screwdrivers, pliers, torque wrench, feeler gauge, tyre gauge, multimeter), safety glasses, safety shoes, nitrile & mechanics gloves",
        "safety_precautions": "Inspect every tool for defects before handling; handle measuring gauges carefully; remove rings/watches; do not operate powered machinery.",
        "required_prior_knowledge": "Module 1 Lessons 2 & 3 (PPE and Tool Identification)",
        "steps": [
            "Wear closed-toe safety shoes and remove loose sleeves, rings, or watches.",
            "Select the correct PPE items for (a) oil handling and (b) 12V electrical inspection.",
            "Identify 8 requested tools from the workshop shadow board or tool tray.",
            "Inspect each selected tool for damage (cracks, splayed jaws, frayed meter leads).",
            "Explain the correct use and one common misuse to avoid for each tool.",
            "Return all tools cleanly to their shadow-board locations.",
        ],
        "expected_outcome": "100% accurate identification of requested tools and PPE with clear safety reasoning and clean tool return.",
        "simulation_note": "If a full workshop shadow board is unavailable, conduct using a portable trainer tool tray and laminated PPE/tool cards (simulated tool-station exercise).",
        "evidence_remarks_guidance": "Attach photo of selected PPE & tool layout tray (no personal IDs) and record any misidentified tools or PPE gaps in trainer remarks.",
        "estimated_duration_minutes": 30,
        "supervision_requirement": "Trainer supervision required to verify tool selection and inspection",
    },
    {
        "existing_pk": 6,
        "task_id": "PT-02",
        "module_code": "MOD-01",
        "title": "Prepare and maintain a workstation",
        "category": "Workshop Foundations",
        "vehicle_type": "General",
        "difficulty_level": "Beginner",
        "description": "Set up a safe, clutter-free two-wheeler service bay, inspect hazards, place drip protection, and restore full housekeeping after work.",
        "learning_objectives": "Prepare a compliant service bay with clear walkways, parts tray, drip pan, and spill-kit readiness, and restore cleanliness after task completion.",
        "tools_equipment": "Centre/paddock stand, drip tray, magnetic parts tray, spill absorbent kit, shop rags, closed oily-rag bin, broom/brush",
        "safety_precautions": "Confirm level floor, clear emergency exit paths, no trailing cords/hoses, and safe handling of oil-contaminated rags.",
        "required_prior_knowledge": "Module 1 Lessons 1 & 4 (Bay Discipline and Workshop Safety)",
        "steps": [
            "Inspect assigned bay floor for oil spots, loose debris, or trip hazards.",
            "Verify emergency exit, fire extinguisher, and spill kit locations.",
            "Position vehicle safely on centre stand (or verify trainer-placed stand) with drip tray underneath if fluids will be checked.",
            "Arrange clean parts tray and required hand tools neatly off walkways.",
            "Identify and mark/resolve any staged workshop hazards.",
            "Clean workbench and floor, segregate waste, and return tools to shadow board.",
        ],
        "expected_outcome": "Clean, hazard-free bay prepared before work and restored to inspection standard afterward.",
        "simulation_note": "If an active service bay is unavailable, use a marked classroom floor bay with staged hazard cards (simulated workstation check).",
        "evidence_remarks_guidance": "Capture before/after workstation bay photo (avoiding customer/personal details) and note housekeeping consistency.",
        "estimated_duration_minutes": 30,
        "supervision_requirement": "Trainer supervision required for vehicle positioning and bay sign-off",
    },
    {
        "existing_pk": 1,
        "task_id": "PT-03",
        "module_code": "MOD-02",
        "title": "Inspect tyre condition and pressure",
        "category": "Wheels & Tyres",
        "vehicle_type": "General",
        "difficulty_level": "Beginner",
        "description": "Inspect front and rear tyre tread, wear indicators, sidewalls, and valves, and measure cold tyre pressure against the vehicle's model-dependent specification.",
        "learning_objectives": "Identify tread/sidewall defects accurately and measure cold PSI/kPa using a calibrated gauge according to the manufacturer manual or placard.",
        "tools_equipment": "Calibrated tyre-pressure gauge, vehicle manual / swingarm specification label, flashlight, safety glasses, workshop inflator (trainer-supervised)",
        "safety_precautions": "Confirm tyres are cold; wear safety glasses during any air check/inflation; NEVER guess pressure values or exceed sidewall maximum rating.",
        "required_prior_knowledge": "Module 1 Safety; Module 2 Lesson 3 (Tyre & Wheel Inspection)",
        "steps": [
            "Confirm vehicle is stable on centre stand and tyres are cold.",
            "Inspect full circumference of front and rear tread, grooves, and Tread Wear Indicators (TWI).",
            "Inspect both sidewalls for cracks, bulges, cuts, or embedded objects, plus valve stem & cap.",
            "Read the model-dependent cold front and rear pressures from the vehicle placard or manual.",
            "Press tyre gauge squarely onto valve stem, record readings, adjust air ONLY under trainer supervision, recheck, and refit dust cap.",
        ],
        "expected_outcome": "Accurate visual tyre report and cold front/rear pressure readings compared against model-dependent manufacturer spec.",
        "simulation_note": "If an inflator airline is unavailable, perform full visual inspection and cold gauge measurement on a display wheel/vehicle (simulated inflation check).",
        "evidence_remarks_guidance": "Photograph gauge reading or clean tyre inspection setup (no number plates) and note cold/warm status and manual spec matched.",
        "estimated_duration_minutes": 25,
        "supervision_requirement": "Trainer supervision required during gauge checks and air inflation",
    },
    {
        "existing_pk": 2,
        "task_id": "PT-04",
        "module_code": "MOD-02",
        "title": "Inspect engine oil level",
        "category": "Engine & Lubrication",
        "vehicle_type": "Petrol",
        "difficulty_level": "Beginner",
        "description": "Verify petrol two-wheeler engine oil level and visual oil condition safely using the manufacturer's model-dependent dipstick or sight-glass procedure.",
        "learning_objectives": "Locate model-dependent oil specs in the service manual, prepare level vehicle stance, check oil level cleanly, and recognise contamination or low-level signs.",
        "tools_equipment": "Manufacturer service manual, clean lint-free rags, drip tray, nitrile gloves, safety glasses",
        "safety_precautions": "Allow hot engine and exhaust to cool before approaching crankcase; wear nitrile gloves and eye protection; never guess oil grades or check procedures.",
        "required_prior_knowledge": "Module 1 PPE; Module 2 Lesson 2 (Engine Oil & Lubrication)",
        "steps": [
            "Position petrol two-wheeler upright on level ground using centre stand and confirm engine is cool enough for safe touch.",
            "Look up the model-dependent oil check procedure (sight glass vs screwed-in or resting dipstick) and recommended grade in the manual.",
            "Wipe dirt away from around the filler cap/dipstick or clean the sight-glass window.",
            "Measure oil level per manual instructions and inspect oil colour/condition on clean rag.",
            "Reinstall filler cap/dipstick securely and record oil level (Normal / Low / Needs Service) on the inspection sheet.",
        ],
        "expected_outcome": "Correct oil level reading recorded per model-dependent manual method with zero spills or dirt contamination.",
        "simulation_note": "If a live petrol vehicle is unavailable, practise using a training engine cutaway/rig or sight-glass/dipstick demonstration model (simulated check).",
        "evidence_remarks_guidance": "Note whether vehicle used dipstick or sight glass and confirm manual lookup was performed before checking.",
        "estimated_duration_minutes": 25,
        "supervision_requirement": "Trainer supervision required; hot-surface check and manual verification mandatory",
    },
    {
        "existing_pk": 3,
        "task_id": "PT-05",
        "module_code": "MOD-02",
        "title": "Perform visual brake inspection",
        "category": "Braking System",
        "vehicle_type": "General",
        "difficulty_level": "Beginner",
        "description": "Conduct a non-invasive visual inspection of front and rear drum/disc brakes, lever/pedal free play, cables, pads/wear indicators, and hydraulic fluid sight glass.",
        "learning_objectives": "Identify brake wear indicators, abnormal free play, and hydraulic leak signs without dismantling safety-critical brake parts.",
        "tools_equipment": "Flashlight, inspection mirror, steel rule (for lever free-play check), manufacturer manual, safety glasses",
        "safety_precautions": "NEVER blow brake dust with compressed air; allow hot rotors to cool; do not adjust or bleed brakes without trainer authorisation and verification.",
        "required_prior_knowledge": "Module 2 Lesson 4 (Brake Inspection & Routine Servicing)",
        "steps": [
            "Secure vehicle on centre stand and confirm brake discs/drums are cool.",
            "Check front brake lever and rear brake pedal firmness and measure free play against the model-dependent manual.",
            "Inspect disc rotor surface and pad wear grooves through calliper window (or drum external wear-indicator pointer).",
            "Check master-cylinder fluid sight glass level and inspect brake hoses/cables for cracks, kinks, or fluid dampness.",
            "Document pass/attention findings clearly and obtain trainer review before any adjustment or movement.",
        ],
        "expected_outcome": "Complete visual brake inspection sheet accurately distinguishing safe condition from items needing senior service.",
        "simulation_note": "If a hydraulic disc vehicle is unavailable, inspect worn vs new sample brake pads/shoes and sight-glass training mock-ups (simulated inspection).",
        "evidence_remarks_guidance": "Record observed lever/pedal play, wear indicator status, and any leak signs; trainer must verify safety-critical items.",
        "estimated_duration_minutes": 35,
        "supervision_requirement": "Trainer supervision required; no unsupervised brake adjustment or vehicle release",
    },
    {
        "existing_pk": 9,
        "task_id": "PT-06",
        "module_code": "MOD-03",
        "title": "Identify 12V electrical components",
        "category": "Electrical Systems",
        "vehicle_type": "General",
        "difficulty_level": "Beginner",
        "description": "Locate and identify 12V auxiliary battery, fuse box, main/blade fuses, wiring harness couplers, starter/horn relay, switches, and lighting loads on a training vehicle or board.",
        "learning_objectives": "Recognise 12V electrical components, read fuse ampere ratings, inspect harness routing/insulation, and verify connector locking tabs safely.",
        "tools_equipment": "12V training board or de-energised two-wheeler, simple wiring diagram, fuse puller, flashlight, safety glasses",
        "safety_precautions": "Switch ignition OFF before inspecting fuse boxes; wear eye protection; remove metal watches/rings; never pull couplers by wires or fit higher-rated fuses.",
        "required_prior_knowledge": "Module 3 Lessons 1, 2 & 3 (Electricity, 12V Battery, Harnesses & Fuses)",
        "steps": [
            "Confirm ignition is OFF, key removed, and metal jewellery removed.",
            "Locate the 12V auxiliary battery, positive (+) and negative (-) terminals, and main/sub fuse box.",
            "Match at least 4 components on the vehicle/board against a simple wiring diagram.",
            "Read the ampere rating on a fuse-box diagram and inspect a removed fuse visually using a plastic fuse puller.",
            "Inspect accessible harness routing near the steering head and frame for chafing or loose couplers.",
        ],
        "expected_outcome": "Accurate identification of 12V components, fuse ratings, and harness condition with zero unsafe probing.",
        "simulation_note": "If an open-frame vehicle is unavailable, conduct on a 12V electrical training board and printed wiring diagram (simulated harness check).",
        "evidence_remarks_guidance": "Note which components and fuse ratings were identified and whether any damaged insulation was spotted.",
        "estimated_duration_minutes": 30,
        "supervision_requirement": "Trainer supervision required; 12V low-voltage components only",
    },
    {
        "existing_pk": 5,
        "task_id": "PT-07",
        "module_code": "MOD-03",
        "title": "Measure voltage on a safe training circuit",
        "category": "Electrical Systems",
        "vehicle_type": "General",
        "difficulty_level": "Beginner",
        "description": "Set up a digital multimeter safely and measure DC voltage across a trainer-approved 12V training circuit or auxiliary battery, plus check continuity on an isolated fuse.",
        "learning_objectives": "Select correct multimeter jacks and DC Volts range, take accurate 12V measurements without short circuits, and keep Ohms/Continuity strictly on de-energised parts.",
        "tools_equipment": "Digital multimeter (CAT-rated with intact leads), approved 12V training circuit/battery, isolated sample fuses, safety glasses, dry gloves",
        "safety_precautions": "NEVER measure resistance (Ω) or continuity on an energised circuit; verify red probe is in V/Ω (not 10A); avoid bridging terminals; NEVER touch EV traction packs.",
        "required_prior_knowledge": "Module 3 Lesson 4 (Multimeter & Basic Electrical Inspection)",
        "steps": [
            "Wear safety glasses, remove jewellery, and inspect multimeter probe insulation.",
            "Insert black probe in COM and red probe in V/Ω socket; verify dial is on DC Volts (20V range).",
            "Confirm with the trainer that the test circuit is an approved 12V training supply.",
            "Measure resting DC voltage across the 12V source/load and record value with unit (V).",
            "On a separate disconnected fuse on the bench (power OFF), switch to Continuity/Ω and test intact vs blown sample fuses.",
            "Switch multimeter OFF and store leads neatly.",
        ],
        "expected_outcome": "Accurate DC voltage reading on safe 12V circuit and safe continuity check on isolated fuse with zero meter misuse.",
        "simulation_note": "Designed for a 12V bench training circuit; if bench power supplies are unavailable, use a trainer-monitored 12V auxiliary battery outside the vehicle.",
        "evidence_remarks_guidance": "Record measured DCV reading and confirm trainee verified meter jack/dial before touching probes.",
        "estimated_duration_minutes": 30,
        "supervision_requirement": "Trainer supervision required; approved 12V training circuits only",
    },
    {
        "existing_pk": 10,
        "task_id": "PT-08",
        "module_code": "MOD-04",
        "title": "Identify EV components using a diagram or display vehicle",
        "category": "EV Systems",
        "vehicle_type": "EV",
        "difficulty_level": "Beginner",
        "description": "Visually locate and explain the role of major electric two-wheeler subsystems (traction battery, BMS, controller, motor, DC-DC converter, charging port) without touching live or HV parts.",
        "learning_objectives": "Identify major EV subsystems accurately on an approved diagram or de-energised display vehicle and explain each component's basic role.",
        "tools_equipment": "De-energised display EV two-wheeler or labelled EV architecture diagram, non-conductive pointer stick, safety glasses",
        "safety_precautions": "VISUAL IDENTIFICATION ONLY. Confirm EV is OFF and charger unplugged. Do NOT open sealed covers, touch orange HV cables, or disconnect any EV plugs.",
        "required_prior_knowledge": "Module 4 Lessons 1, 2 & 3 (EV Architecture, Battery/BMS, Motors & Controllers)",
        "steps": [
            "Confirm display EV is switched OFF, charger unplugged, and bay safety cones placed (or open labelled EV diagram).",
            "Point out (without pulling cables) the charging port, traction battery enclosure, and BMS indicator/location.",
            "Identify the motor controller, drive motor (hub or mid-drive), and DC-DC converter area.",
            "Explain in simple words how energy flows from charger -> traction battery -> controller -> motor, and DC-DC -> 12V lights.",
            "State clearly which parts a beginner must never open or disconnect.",
        ],
        "expected_outcome": "Accurate visual identification and plain-language explanation of all 6 major EV subsystems with zero boundary violations.",
        "simulation_note": "SIMULATION READY: If a display EV two-wheeler is unavailable, complete using the SparkL EV architecture diagram and component-matching cards.",
        "evidence_remarks_guidance": "Photograph non-invasive pointing/diagram review (no customer/personal data) and record trainer confirmation of safety boundary awareness.",
        "estimated_duration_minutes": 30,
        "supervision_requirement": "Trainer supervision required; strictly non-invasive visual check only",
    },
    {
        "existing_pk": 11,
        "task_id": "PT-09",
        "module_code": "MOD-04",
        "title": "Recognise and report EV safety hazards",
        "category": "EV Systems",
        "vehicle_type": "EV",
        "difficulty_level": "Supervised Advanced",
        "description": "Inspect an EV bay/disconnected charger externally for high-voltage warning decals, orange cabling integrity, and battery damage indicators, and classify beginner-safe vs specialist-escalation scenarios.",
        "learning_objectives": "Spot external EV hazards (damaged charger cord, scorched pins, swollen/dented battery housing, nicked orange insulation) and execute immediate stop-and-escalate protocol.",
        "tools_equipment": "Safety cones/barrier, flashlight, inspection mirror, disconnected sample EV charger, EV hazard scenario cards, safety glasses",
        "safety_precautions": "CRITICAL HIGH-VOLTAGE SAFETY BOUNDARY: Beginners must NEVER open traction packs, touch damaged batteries, or probe HV circuits. Specialist authorisation is mandatory for any HV intervention.",
        "required_prior_knowledge": "Module 4 Lesson 4 (EV Hazard Awareness & Safe Work Boundaries); PT-08",
        "steps": [
            "Set safety cone/boundary around the EV inspection area and confirm any charger is unplugged from mains and vehicle.",
            "Visually inspect a disconnected EV charger cable, plug housing, and pins for cracks, fraying, or scorching.",
            "Visually inspect external EV warning labels, battery enclosure underside/casing, and visible orange cable sheathing using a flashlight/mirror (no hand contact).",
            "Review 4 workshop scenarios and classify each as 'Beginner-Safe' or 'Stop & Escalate to Authorised Specialist'.",
            "Demonstrate the exact stop-work and trainer/specialist escalation report.",
        ],
        "expected_outcome": "100% correct hazard recognition and escalation decisions with zero unsafe contact.",
        "simulation_note": "SIMULATION READY: If a physical EV or charger is unavailable, conduct using printed/digital EV hazard scenario cards and damaged-cord mock-ups.",
        "evidence_remarks_guidance": "Safety-critical assessment: any attempt to touch/open HV parts or failure to escalate a simulated HV fault MUST fail safety criteria.",
        "estimated_duration_minutes": 40,
        "supervision_requirement": "Direct trainer supervision & specialist boundary rules mandatory",
    },
    {
        "existing_pk": 7,
        "task_id": "PT-10",
        "module_code": "MOD-05",
        "title": "Complete a routine inspection job card",
        "category": "Periodic Inspection",
        "vehicle_type": "General",
        "difficulty_level": "Intermediate",
        "description": "Perform a structured walk-around inspection (controls, lights, tyres, brakes, fluids, leaks, fasteners) under trainer supervision and document findings accurately on a job card.",
        "learning_objectives": "Combine foundation inspection steps in a logical sequence and produce an accurate, legible job card ready for supervisor review.",
        "tools_equipment": "Job card form, pen/clipboard, calibrated tyre gauge, flashlight, safety glasses, centre stand",
        "safety_precautions": "Verify vehicle stand stability; wear PPE; use fictional/masked vehicle IDs in training records; obtain trainer sign-off before release.",
        "required_prior_knowledge": "Modules 1–4 and PT-03, PT-04, PT-05; Module 5 Lesson 1",
        "steps": [
            "Secure training vehicle on centre stand, wear PPE, and fill job-card header with fictional training ID.",
            "Check controls (throttle return, brake levers, steering play) and lighting/horn circuits.",
            "Perform visual tyre & cold pressure check, visual brake check, and oil level check (if petrol).",
            "Check drive chain/belt visually, coolant level (if applicable), visible leaks, and accessible fasteners.",
            "Record every observation objectively on the job card and present to the trainer for verification.",
        ],
        "expected_outcome": "Complete, accurate routine inspection job card signed off by the supervising trainer.",
        "simulation_note": "If a full vehicle is unavailable, inspect available subsystem rigs or complete from a supervised trainer walk-around station (simulated job card).",
        "evidence_remarks_guidance": "Attach photo of completed job card (using fictional customer data) and record any missed inspection points.",
        "estimated_duration_minutes": 50,
        "supervision_requirement": "Trainer supervision and final checklist verification required",
    },
    {
        "existing_pk": 8,
        "task_id": "PT-11",
        "module_code": "MOD-05",
        "title": "Identify basic visible faults",
        "category": "Diagnostics",
        "vehicle_type": "General",
        "difficulty_level": "Intermediate",
        "description": "Use non-invasive visual and interlock checks to separate symptom from root cause on staged or simulated faults (e.g. kill switch, blown fuse, loose 12V terminal, worn tyre, disconnected coupler).",
        "learning_objectives": "Apply logical symptom-to-check steps safely without guesswork or unauthorised disassembly, and state clearly when a fault must be referred.",
        "tools_equipment": "Inspection checklist, flashlight, digital multimeter (12V safe only), safety glasses",
        "safety_precautions": "Do NOT dismantle sealed assemblies, bypass safety interlocks, or probe HV EV circuits. Refer complex or internal faults immediately.",
        "required_prior_knowledge": "Modules 2, 3, 4 & Module 5 Lesson 3",
        "steps": [
            "Read the staged complaint symptom on the job card without assuming a cause.",
            "Verify safety setup and check non-invasive switches/interlocks (ignition, kill switch, side-stand switch, brake start switch).",
            "Inspect visible fuses, 12V terminals, couplers, tyres, brakes, and fluid levels.",
            "Identify the most likely visible fault or confirm that specialist diagnostic escalation is needed.",
            "Record observations and present recommended next safe check to the trainer.",
        ],
        "expected_outcome": "Logical written fault identification separating observed evidence from assumptions and respecting safety boundaries.",
        "simulation_note": "SIMULATION READY: Designed to run safely on staged training boards, safe fault-planted training rigs, or written/photo fault scenarios.",
        "evidence_remarks_guidance": "Note whether trainee checked simple interlocks before guessing complex causes and respected all safety boundaries.",
        "estimated_duration_minutes": 40,
        "supervision_requirement": "Trainer supervision required before touching or disconnecting any component",
    },
    {
        "existing_pk": 12,
        "task_id": "PT-12",
        "module_code": "MOD-06",
        "title": "Complete a service-record spreadsheet",
        "category": "Workplace Readiness",
        "vehicle_type": "General",
        "difficulty_level": "Beginner",
        "description": "Transcribe fictional training job-card records into a clean spreadsheet table with numeric duration totals, and draft a concise status email reporting findings.",
        "learning_objectives": "Organise workshop data in spreadsheet rows/columns using clean numeric fields and SUM formulas, and write a clear professional status email.",
        "tools_equipment": "Computer or tablet with spreadsheet & text/email editor, sample fictional job cards",
        "safety_precautions": "Use ONLY fictional customer/vehicle data in practice records—never enter real customer personal phone numbers, addresses, or number plates.",
        "required_prior_knowledge": "Module 6 Lessons 1, 2 & 3",
        "steps": [
            "Create a spreadsheet with headers: Date, Job Card ID, Vehicle Type, Task Performed, Duration (Min), Status, Trainer.",
            "Enter at least 5 fictional service records cleanly with plain numbers in Duration (Min).",
            "Insert a SUM formula to calculate total service minutes and convert to hours.",
            "Verify accuracy against the source job cards (zero typos in IDs or numbers).",
            "Draft a 4-line professional email to a supervisor summarising one flagged safety/maintenance item.",
        ],
        "expected_outcome": "Accurate service-record spreadsheet with working total formula and a clear, polite supervisor status email.",
        "simulation_note": "If computers are limited, trainees may structure the table and email draft on a printed grid template first before digital entry (simulated digital log).",
        "evidence_remarks_guidance": "Review spreadsheet formula correctness, absence of real personal data, and clarity of the status email.",
        "estimated_duration_minutes": 40,
        "supervision_requirement": "Trainer/admin review of completed digital table and email draft",
    },
]


def _backup_existing_db() -> None:
    if not DB_PATH.exists():
        return
    backups_dir = DATA_DIR / "backups"
    backups_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    dst = backups_dir / f"sparkl_pre_sync_{ts}.db"
    src_conn = sqlite3.connect(str(DB_PATH))
    dst_conn = sqlite3.connect(str(dst))
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()


def sync_proposed_curriculum(force: bool = False) -> bool:
    """Idempotently populate/upgrade the 60-hour curriculum, 22 lessons, 6 quizzes, and PT-01..PT-12."""
    conn = get_connection()
    try:
        ver_row = conn.execute(
            "SELECT value FROM app_settings WHERE key = 'curriculum_version'"
        ).fetchone()
        if not force and ver_row and ver_row["value"] == CURRICULUM_VERSION:
            return False
    finally:
        conn.close()

    # Back up database before applying content migration
    _backup_existing_db()
    now = utc_now_iso()

    with db_transaction() as conn:
        module_pk_by_code: dict[str, int] = {}

        # 1. Upsert the 6 modules without creating duplicates
        for idx, m in enumerate(MODULES_SPEC, start=1):
            existing_mod = conn.execute(
                "SELECT id FROM modules WHERE module_code = ?", (m["code"],)
            ).fetchone()
            if existing_mod:
                mpk = existing_mod["id"]
                conn.execute(
                    """
                    UPDATE modules SET
                        title = ?, description = ?, learning_objectives = ?,
                        planned_hours = ?, learn_hours = ?, practise_hours = ?, prove_hours = ?,
                        topics_json = ?, practical_activities_json = ?, assessment_evidence_json = ?,
                        safety_notes = ?, safety_restrictions = ?, sort_order = ?,
                        is_proposed_curriculum = 1, is_archived = 0, updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        m["title"], m["description"], m["learning_objectives"],
                        m["planned_hours"], m["learn_hours"], m["practise_hours"], m["prove_hours"],
                        json.dumps(m["topics"]), json.dumps(m["practical_activities"]),
                        json.dumps(m["assessment_evidence"]), m["safety_notes"],
                        m["safety_restrictions"], idx, now, mpk,
                    ),
                )
            else:
                cur = conn.execute(
                    """
                    INSERT INTO modules (
                        module_code, title, description, learning_objectives,
                        planned_hours, learn_hours, practise_hours, prove_hours,
                        topics_json, practical_activities_json, assessment_evidence_json,
                        safety_notes, safety_restrictions, sort_order,
                        is_proposed_curriculum, is_archived, is_demo, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 0, 1, ?, ?)
                    """,
                    (
                        m["code"], m["title"], m["description"], m["learning_objectives"],
                        m["planned_hours"], m["learn_hours"], m["practise_hours"], m["prove_hours"],
                        json.dumps(m["topics"]), json.dumps(m["practical_activities"]),
                        json.dumps(m["assessment_evidence"]), m["safety_notes"],
                        m["safety_restrictions"], idx, now, now,
                    ),
                )
                mpk = cur.lastrowid
            module_pk_by_code[m["code"]] = mpk

            # 2. Upsert lessons by sort_order inside this module (preserves lesson_completions FKs)
            existing_lessons = conn.execute(
                "SELECT id, sort_order FROM lessons WHERE module_pk = ? ORDER BY sort_order ASC, id ASC",
                (mpk,),
            ).fetchall()
            existing_by_order = {r["sort_order"]: r["id"] for r in existing_lessons}
            for l_idx, l in enumerate(m["lessons"], start=1):
                l_id = existing_by_order.get(l_idx)
                if l_id:
                    conn.execute(
                        """
                        UPDATE lessons SET
                            title = ?, learning_outcomes = ?, content = ?,
                            procedures_json = ?, examples = ?, common_mistakes = ?,
                            summary = ?, knowledge_checks_json = ?, duration_minutes = ?,
                            diagram_url = ?, safety_notes = ?, sort_order = ?, updated_at = ?
                        WHERE id = ?
                        """,
                        (
                            l["title"], l["learning_outcomes"], l["content"],
                            json.dumps(l["procedures"]), l["examples"], l["common_mistakes"],
                            l["summary"], json.dumps(l["knowledge_checks"]), l["duration_minutes"],
                            l["diagram_url"], l["safety_notes"], l_idx, now, l_id,
                        ),
                    )
                else:
                    conn.execute(
                        """
                        INSERT INTO lessons (
                            module_pk, title, learning_outcomes, content,
                            procedures_json, examples, common_mistakes, summary,
                            knowledge_checks_json, duration_minutes, diagram_url,
                            video_url, safety_notes, sort_order, is_demo, created_at, updated_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '', ?, ?, 1, ?, ?)
                        """,
                        (
                            mpk, l["title"], l["learning_outcomes"], l["content"],
                            json.dumps(l["procedures"]), l["examples"], l["common_mistakes"],
                            l["summary"], json.dumps(l["knowledge_checks"]), l["duration_minutes"],
                            l["diagram_url"], l["safety_notes"], l_idx, now, now,
                        ),
                    )

            # 3. Upsert Module Quiz & Questions (preserves quiz_attempts FKs)
            qspec = QUIZZES_SPEC[m["code"]]
            existing_quiz = conn.execute(
                "SELECT id FROM quizzes WHERE module_pk = ? ORDER BY id ASC LIMIT 1", (mpk,)
            ).fetchone()
            if existing_quiz:
                qpk = existing_quiz["id"]
                conn.execute(
                    """
                    UPDATE quizzes SET title = ?, description = ?, passing_score = ?, is_active = 1, updated_at = ?
                    WHERE id = ?
                    """,
                    (qspec["title"], qspec["description"], qspec["passing_score"], now, qpk),
                )
            else:
                qcur = conn.execute(
                    """
                    INSERT INTO quizzes (module_pk, title, description, passing_score, is_active, is_demo, created_at, updated_at)
                    VALUES (?, ?, ?, ?, 1, 1, ?, ?)
                    """,
                    (mpk, qspec["title"], qspec["description"], qspec["passing_score"], now, now),
                )
                qpk = qcur.lastrowid

            existing_qq = conn.execute(
                "SELECT id FROM quiz_questions WHERE quiz_pk = ? ORDER BY sort_order ASC, id ASC",
                (qpk,),
            ).fetchall()
            for q_idx, (qt, qtext, opts, corr, expl) in enumerate(qspec["questions"], start=1):
                if q_idx <= len(existing_qq):
                    qq_id = existing_qq[q_idx - 1]["id"]
                    conn.execute(
                        """
                        UPDATE quiz_questions SET
                            question_type = ?, question_text = ?, options_json = ?,
                            correct_answer = ?, explanation = ?, sort_order = ?
                        WHERE id = ?
                        """,
                        (qt, qtext, json.dumps(opts), corr, expl, q_idx, qq_id),
                    )
                else:
                    conn.execute(
                        """
                        INSERT INTO quiz_questions (
                            quiz_pk, question_type, question_text, options_json,
                            correct_answer, explanation, sort_order, is_demo
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, 1)
                        """,
                        (qpk, qt, qtext, json.dumps(opts), corr, expl, q_idx),
                    )

        # 4. Upsert PT-01..PT-12 cleanly without duplicating existing tasks or breaking attempt/assessment FKs
        for pt in PRACTICAL_TASKS_SPEC:
            mpk = module_pk_by_code.get(pt["module_code"])
            target_row = conn.execute(
                "SELECT id FROM practical_tasks WHERE task_id = ?", (pt["task_id"],)
            ).fetchone()
            if not target_row and pt.get("existing_pk"):
                target_row = conn.execute(
                    "SELECT id FROM practical_tasks WHERE id = ?", (pt["existing_pk"],)
                ).fetchone()

            if target_row:
                tpk = target_row["id"]
                conn.execute(
                    """
                    UPDATE practical_tasks SET
                        task_id = ?, module_pk = ?, title = ?, category = ?,
                        vehicle_type = ?, difficulty_level = ?, description = ?,
                        learning_objectives = ?, tools_equipment = ?, safety_precautions = ?,
                        required_prior_knowledge = ?, steps_json = ?, expected_outcome = ?,
                        simulation_note = ?, evidence_remarks_guidance = ?,
                        estimated_duration_minutes = ?, supervision_requirement = ?,
                        status = 'Active', updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        pt["task_id"], mpk, pt["title"], pt["category"],
                        pt["vehicle_type"], pt["difficulty_level"], pt["description"],
                        pt["learning_objectives"], pt["tools_equipment"], pt["safety_precautions"],
                        pt["required_prior_knowledge"], json.dumps(pt["steps"]), pt["expected_outcome"],
                        pt["simulation_note"], pt["evidence_remarks_guidance"],
                        pt["estimated_duration_minutes"], pt["supervision_requirement"],
                        now, tpk,
                    ),
                )
            else:
                cur = conn.execute(
                    """
                    INSERT INTO practical_tasks (
                        task_id, module_pk, title, category, vehicle_type, difficulty_level,
                        description, learning_objectives, tools_equipment, safety_precautions,
                        required_prior_knowledge, steps_json, expected_outcome,
                        simulation_note, evidence_remarks_guidance,
                        estimated_duration_minutes, supervision_requirement, status,
                        is_demo, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Active', 1, ?, ?)
                    """,
                    (
                        pt["task_id"], mpk, pt["title"], pt["category"],
                        pt["vehicle_type"], pt["difficulty_level"], pt["description"],
                        pt["learning_objectives"], pt["tools_equipment"], pt["safety_precautions"],
                        pt["required_prior_knowledge"], json.dumps(pt["steps"]), pt["expected_outcome"],
                        pt["simulation_note"], pt["evidence_remarks_guidance"],
                        pt["estimated_duration_minutes"], pt["supervision_requirement"],
                        now, now,
                    ),
                )
                tpk = cur.lastrowid

            # Refresh task_criteria with the comprehensive 10-point safety & competency checklist
            # (assessment_criterion_results uses ON DELETE SET NULL and snapshots criterion_text)
            conn.execute("DELETE FROM task_criteria WHERE task_pk = ?", (tpk,))
            for c_idx, (c_text, is_sc, is_mand) in enumerate(STANDARD_ASSESSMENT_CRITERIA, start=1):
                conn.execute(
                    """
                    INSERT INTO task_criteria (task_pk, criterion_text, is_safety_critical, is_mandatory, sort_order, is_demo)
                    VALUES (?, ?, ?, ?, ?, 1)
                    """,
                    (tpk, c_text, is_sc, is_mand, c_idx),
                )

        # Clean up any legacy demo attempt phrasing that mentioned an invented oil grade or old wheel removal title
        conn.execute(
            """
            UPDATE practice_attempts
            SET work_performed = 'Inspected engine oil level via dipstick per model manual and checked filler seal.',
                tools_used = 'Manufacturer manual, clean lint-free rag, nitrile gloves, safety glasses'
            WHERE attempt_id = 'ATT-DEMO-0002' AND is_demo = 1
            """
        )
        conn.execute(
            """
            UPDATE practice_attempts
            SET work_performed = 'Identified workshop hand tools and selected PPE for bay workstation setup under supervision.',
                tools_used = 'Shadow board tools, safety glasses, safety shoes, nitrile gloves',
                observations = 'Awaiting formal trainer checklist sign-off.'
            WHERE attempt_id = 'ATT-DEMO-0008' AND is_demo = 1
            """
        )

        conn.execute(
            "INSERT OR REPLACE INTO app_settings (key, value, updated_at) VALUES ('curriculum_version', ?, ?)",
            (CURRICULUM_VERSION, now),
        )

    return True
