#!/usr/bin/env python3
"""
scripts/generate_golden_v2.py

Generates Golden Set v2 for human evaluator calibration:
- 3 roles: customer_support, sales_executive, software_developer
- 4 tiers: strong, mediocre, weak, off-topic
- 3 answers per role x tier = 36 total answers
- Realistic Indian English spoken style with natural fillers ("actually", "basically", "you know")
  and natural STT-style errors.
- Tied directly to real question IDs in data/questions/*.yaml.

Outputs:
1. data/golden_set/for_human_scoring_v2.csv (shuffled, blank score columns)
2. data/golden_set/answer_key_DO_NOT_OPEN.csv (row_id, tier)
"""

import os
import sys
import csv
import random
import yaml
from typing import Dict, List, Any

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QUESTIONS_DIR = os.path.join(REPO_ROOT, "data", "questions")
GOLDEN_DIR = os.path.join(REPO_ROOT, "data", "golden_set")

ANSWERS_DATA: List[Dict[str, str]] = [
    # -------------------------------------------------------------
    # CUSTOMER SUPPORT (12 answers)
    # -------------------------------------------------------------
    # Strong
    {
        "role": "customer_support",
        "question_id": "customer_support_fresher_1",
        "tier": "strong",
        "answer_text": "Actually, first thing I do is I listen without interrupting at all, because the customer is already very stressed, you know. I use the HEAT framework—Hear them out, Empathize, Apologize for the inconvenience, and Take ownership. Like in my previous internship, a customer called shouting because their Diwali gift package was delayed by 3 days. I told them, 'I completely understand how frustrating this is, sir, and I will personally track this down for you.' I checked our internal logistics portal, found the package was stuck at the regional hub due to a routing scan error, immediately expedited a replacement via express delivery at zero charge, and sent them direct tracking on WhatsApp. The replacement arrived the next afternoon, and the customer actually rated the call 5 stars on CSAT."
    },
    {
        "role": "customer_support",
        "question_id": "customer_support_1-3_years_1",
        "tier": "strong",
        "answer_text": "Right, so when a customer threatens cancellation or a 1-star review, basically the worst thing is getting defensive or quoting policy immediately. First, I validate their frustration and acknowledge the business impact on their side. I tell them, 'I hear you, and if I were in your position facing this billing glitch, I would feel the exact same way.' Then I ask clarifying questions to isolate the root issue. Recently, an enterprise user had three recurring billing deductions due to a failed webhook sync. I placed them on a brief two minute hold while I liaised with our finance team, initiated an instant refund of Rs 14500, and credited one month free subscription as goodwill gesture. Then I walked them through their dashboard live to confirm the balance was zeroed. They ended up renewing their annual contract instead of cancelling."
    },
    {
        "role": "customer_support",
        "question_id": "customer_support_1-3_years_2",
        "tier": "strong",
        "answer_text": "During a major outage, basically ticket inflow spikes like 500%, so ad-hoc handling fails completely. What I do is triage based on business impact and user tier—P1 critical outages affecting core login or payment gateways take top priority. I use Zendesk macros and automated bulk tags to segment tickets instantly. Then I work with our incident manager to pin a live banner on the help center so users know our engineering team is actively investigating, which reduces repetitive tickets by about 40%. Meanwhile, for high-touch enterprise accounts, I send proactive personalized status updates every 30 minutes until resolution. Once the incident is resolved, I send a structured closure note with root cause summary and verify that every pending ticket in the queue is confirmed working before marking solved."
    },
    # Mediocre
    {
        "role": "customer_support",
        "question_id": "customer_support_fresher_2",
        "tier": "mediocre",
        "answer_text": "Yeah, so if I don't know the answer, basically I will not give wrong information to the customer, you know. I will tell the customer please wait for two minutes while I check with my team or my senior. Then I will search our internal knowledge base or FAQ documentation. If it is there, I will explain to them nicely. If still not there, then I tell them I will create a ticket and get back to them by email within end of day. So that way customer does not get angry and we can find the proper answer."
    },
    {
        "role": "customer_support",
        "question_id": "customer_support_1-3_years_4",
        "tier": "mediocre",
        "answer_text": "Actually, to maintain high CSAT and FCR, I try to answer calls very fast and be polite. I greet them with pleasant voice and make sure I understand what they are asking. In my current job, our target is 85% CSAT and I usually get around 82 to 84%. I try to solve the issue on the first call itself by checking their account details properly so they don't have to call back again. And if SLA is running out, I take help from team leader so tickets don't breach."
    },
    {
        "role": "customer_support",
        "question_id": "customer_support_fresher_3",
        "tier": "mediocre",
        "answer_text": "Yes, like once an elderly customer called because OTP was not coming on their phone and they thought our app is hacked. So I explained to them calmly that actually it is not hacked, but sometimes network congestion or SMS spam filters block the banking messages. I told them like it is just like a postman waiting at the gate, simple analogy you know. Then I guided them to clear cache and restart the phone, and OTP came. So they understood and were happy."
    },
    # Weak
    {
        "role": "customer_support",
        "question_id": "customer_support_fresher_6",
        "tier": "weak",
        "answer_text": "If they still want manager after I gave solution, I will just transfer the call to manager. Because what can I do, if they don't want to listen to agent then manager has to handle them only."
    },
    {
        "role": "customer_support",
        "question_id": "customer_support_1-3_years_5",
        "tier": "weak",
        "answer_text": "Company policy is company policy, we cannot change it. I told them refund period is 7 days and you are calling on 15th day so system will not allow. They were arguing a lot but I told them rule is rule so nothing can be done from our end."
    },
    {
        "role": "customer_support",
        "question_id": "customer_support_fresher_4",
        "tier": "weak",
        "answer_text": "I just drink water and take deep breath. In customer support every day same questions come again and again so I just read the script and finish the call as soon as possible."
    },
    # Off-topic
    {
        "role": "customer_support",
        "question_id": "customer_support_fresher_5",
        "tier": "off-topic",
        "answer_text": "Actually in college we had this annual cultural fest called Tarang, and I was in the sponsorship committee. We had to raise 2 lakhs from local restaurants and coaching centers. My friend fell sick on the final day, so I had to manage the stage lighting and sound setup all by myself until 2 AM. The event was a huge success and our principal gave me a certificate for event coordination."
    },
    {
        "role": "customer_support",
        "question_id": "customer_support_1-3_years_3",
        "tier": "off-topic",
        "answer_text": "Yeah, basically I am very passionate about digital marketing and SEO. Last year I started my own Instagram page for street food reviews in Bangalore, and I learned how to use Canva and hashtags to grow followers. Within six months I reached 15,000 followers and collaborated with five cafes for paid promotions. It taught me how algorithms work."
    },
    {
        "role": "customer_support",
        "question_id": "customer_support_1-3_years_6",
        "tier": "off-topic",
        "answer_text": "Actually I prefer working from office rather than work from home because internet at my hometown has frequent power cuts and broadband speed is very low. In office we have high speed fiber and cafeteria, so it is much better for team bonding and playing table tennis during evening breaks."
    },

    # -------------------------------------------------------------
    # SALES EXECUTIVE (12 answers)
    # -------------------------------------------------------------
    # Strong
    {
        "role": "sales_executive",
        "question_id": "sales_executive_fresher_1",
        "tier": "strong",
        "answer_text": "First of all, I would never do a generic cold feature dump, you know. Before reaching out, I spend ten minutes researching their company on LinkedIn and Tracxn to identify their likely operational bottleneck. When I connect with the prospect, my opening hook focuses entirely on their business problem. For example, 'Hello Rajesh, noticed your team recently expanded your delivery fleet across Delhi NCR; most operations heads we talk to at this scale lose 15 to 20 hours weekly tracking multi-vendor invoices manually. We helped Zepto streamline this exact reconciliation with automated three-way PO matching.' Then instead of pushing a demo immediately, I ask an open-ended qualification question like, 'How is your team currently handling invoice exceptions during peak weekends?' This shifts the dynamic from a sales pitch to a consultation, which gets a 30% higher meeting booking rate."
    },
    {
        "role": "sales_executive",
        "question_id": "sales_executive_1-3_years_1",
        "tier": "strong",
        "answer_text": "I follow the MEDDPICC framework for discovery. In the first 15 minutes, my goal is not to present our deck, but to uncover what I call the 'implicated pain'—not just what is broken, but how much money or time that broken process costs their organization. I start with high-level situational questions, then drill down into impact: 'When this server latency occurs during month-end closing, what happens to your finance team's reporting deadlines, and what does that delay cost in contractor overtime?' Once the economic pain is quantified, I identify who holds the actual budget—the Economic Buyer—and uncover their internal Decision Criteria and paper process. In my last quarter at my SaaS firm, doing this deep discovery upfront increased our proposal-to-close ratio from 22% to 41%."
    },
    {
        "role": "sales_executive",
        "question_id": "sales_executive_1-3_years_2",
        "tier": "strong",
        "answer_text": "Actually, yes! Last year we were competing for a 35 lakh annual contract against an established market leader who was offering a 20% discount on license fees. The prospect's procurement team was pushing hard to sign with them. Instead of getting into a race-to-the-bottom price war, I arranged a joint technical session with their VP of Engineering and our solution architect. We demonstrated that while the competitor had a cheaper upfront license, their implementation required 6 months of paid professional services and lacked native Indian GST and UPI integration, whereas our solution was live in 3 weeks out of the box. We calculated a 3-year Total Cost of Ownership model showing they would actually save 12 lakhs overall with us. The VP of Tech signed off and we closed the deal without dropping our core platform pricing."
    },
    # Mediocre
    {
        "role": "sales_executive",
        "question_id": "sales_executive_fresher_2",
        "tier": "mediocre",
        "answer_text": "Rejection is very common in sales, like 80% people say no or cut the call. So I don't feel bad about it. When they say no, I politely ask them, 'Sir, can I know the reason why you are not interested right now?' If they say budget issue or already using something, I try to tell them our product has good features and affordable pricing. But if they are busy or rude, I say 'Thank you, have a nice day' and call the next lead on my dialer list."
    },
    {
        "role": "sales_executive",
        "question_id": "sales_executive_1-3_years_4",
        "tier": "mediocre",
        "answer_text": "Basically, pipeline management is all about keeping sufficient leads in CRM. I make sure my pipeline is at least 3x of my monthly quota. Every morning at 9:30 AM I open HubSpot and filter deals by stage—prospecting, demo done, and negotiation. I follow up with hot leads first who attended demo last week. Then in the afternoon I do cold calling for 2 hours to add new contacts. That way pipeline doesn't dry up at month end."
    },
    {
        "role": "sales_executive",
        "question_id": "sales_executive_fresher_4",
        "tier": "mediocre",
        "answer_text": "I prioritize based on lead score and urgency. If a lead has requested a quote or called back, I follow up with them within 1 hour because they are high intent. For colder leads, I schedule automated email sequences in our CRM tool. And I write down top 5 to-do items in my diary every morning so I don't forget any client meeting."
    },
    # Weak
    {
        "role": "sales_executive",
        "question_id": "sales_executive_fresher_6",
        "tier": "weak",
        "answer_text": "I will just say yes we have it or it will come next week, so that deal does not slip. Then once they sign agreement we can figure it out with tech team later."
    },
    {
        "role": "sales_executive",
        "question_id": "sales_executive_1-3_years_5",
        "tier": "weak",
        "answer_text": "Client asked for 40% discount, but boss said maximum 10%. So I told client take 10% or leave it. They thought for two days and finally agreed because they had no other choice."
    },
    {
        "role": "sales_executive",
        "question_id": "sales_executive_1-3_years_6",
        "tier": "weak",
        "answer_text": "I just keep sending 'Hi please find attached quote, looking forward to your update' email every 3 days. If they don't reply after 4 emails, I mark them lost in CRM and move on."
    },
    # Off-topic
    {
        "role": "sales_executive",
        "question_id": "sales_executive_fresher_3",
        "tier": "off-topic",
        "answer_text": "Actually last Diwali my family wanted to go to Shimla for vacation, but I really wanted to go to Goa with my cousins. I showed my parents train ticket prices and weather forecast, but my father said it is too crowded. In the end we booked hotel in Manali and went there by road, which was very cold and traffic was terrible."
    },
    {
        "role": "sales_executive",
        "question_id": "sales_executive_fresher_5",
        "tier": "off-topic",
        "answer_text": "I was training for half marathon in Mumbai last January. My target was to finish 21 kilometers under 2 hours. I woke up at 5 AM every day for three months and ran along Marine Drive. On race day I had a bad knee cramp at kilometer 16, but I took an energy gel and finished in 2 hours and 8 minutes."
    },
    {
        "role": "sales_executive",
        "question_id": "sales_executive_1-3_years_3",
        "tier": "off-topic",
        "answer_text": "Actually I have invested in crypto and mutual funds since 2021. When market crashed in 2022 during Russia Ukraine war, my portfolio was down 35%. Many of my friends panic sold, but I kept doing SIP in Nifty 50 and Ethereum every month. Now my returns are over 40% CAGR."
    },

    # -------------------------------------------------------------
    # SOFTWARE DEVELOPER (12 answers)
    # -------------------------------------------------------------
    # Strong
    {
        "role": "software_developer",
        "question_id": "software_developer_fresher_2",
        "tier": "strong",
        "answer_text": "Basically, a process is an independent executing program with its own dedicated virtual memory space, file descriptors, and PCB, so context switching between processes is relatively expensive because you have to flush TLB caches. On the other hand, threads are lightweight execution units that exist within a process and share the same heap, code segment, and open files, having only their own stack and registers. You would use multithreading when tasks are I/O-bound—like making concurrent HTTP calls or reading disk blocks—or CPU-bound tasks that can be parallelized across multi-core processors without process overhead. For example, in our college project, we built a web crawler using Python's asyncio and thread pools for DNS resolution, which reduced crawl latency by 4x compared to sequential processing."
    },
    {
        "role": "software_developer",
        "question_id": "software_developer_1-3_years_1",
        "tier": "strong",
        "answer_text": "Right, for scalable REST APIs, I structure endpoints around resource-oriented URI naming using standard HTTP verbs like GET, POST, PUT, and DELETE. For versioning, I prefer URI path versioning like `/api/v1/resource` because it is explicit and works seamlessly across CDNs and caching layers. For error handling, I follow RFC 7807 Problem Details format—returning consistent JSON payloads with machine-readable error codes, human messages, and field-level validation errors, paired with accurate HTTP status codes like 400 for bad request and 422 for unprocessable entity. For security, I enforce JWT authentication with short 15-minute expiration and rotating refresh tokens, rate limiting via Redis token bucket algorithm, input sanitation to prevent SQLi and XSS, and CORS policies strictly whitelisting trusted frontend origins."
    },
    {
        "role": "software_developer",
        "question_id": "software_developer_1-3_years_2",
        "tier": "strong",
        "answer_text": "Yes, in my previous role, our order history endpoint latency spiked from 80ms to over 3.2 seconds during Diwali flash sales on our PostgreSQL cluster. I examined `pg_stat_statements` and identified that queries filtering by `merchant_id` and `created_at` were doing sequential table scans over 8 million rows. I ran `EXPLAIN ANALYZE` and noticed a single-column index on `merchant_id` was being ignored because of sorting on timestamp. I created a composite B-tree index on `(merchant_id, created_at DESC)` using the `CONCURRENTLY` keyword so production writes wouldn't be locked during index creation. That single change flipped the query execution plan to an index-only scan, dropping p99 response time from 3.2 seconds down to 18 milliseconds, and CPU utilization on the primary database dropped by 45%."
    },
    # Mediocre
    {
        "role": "software_developer",
        "question_id": "software_developer_fresher_1",
        "tier": "mediocre",
        "answer_text": "Yes, OOP has four main pillars: Encapsulation, Abstraction, Inheritance, and Polymorphism. Encapsulation means hiding data using private variables and public getters and setters. Abstraction is showing only essential features using interfaces. Inheritance is reusing code from parent class to child class with `extends` keyword. And Polymorphism is method overloading and overriding. In my final year project, which was an e-commerce website, I created a base `User` class and inherited `Customer` and `Admin` classes from it. So that way I applied OOP concepts."
    },
    {
        "role": "software_developer",
        "question_id": "software_developer_1-3_years_4",
        "tier": "mediocre",
        "answer_text": "When requirements change mid-sprint, basically I don't start coding immediately. I set up a quick 15-minute sync with the product manager to clarify the acceptance criteria. If the change is small, like changing a UI button or adding a field in payload, I try to accommodate it within the existing sprint estimate. But if it is a major architectural shift, I explain the impact on sprint velocity and ask them to either swap out an existing story from the sprint backlog or move the new requirement to the next sprint planning."
    },
    {
        "role": "software_developer",
        "question_id": "software_developer_fresher_5",
        "tier": "mediocre",
        "answer_text": "Basically, SQL database is like an Excel spreadsheet where data is stored in fixed rows and columns, with strict rules and tables linked to each other, like MySQL or Oracle. NoSQL database is like a folder containing Word documents or JSON notes where each document can have different fields without fixed structure, like MongoDB. So if your data is very structured you use SQL, and if it changes frequently you use NoSQL."
    },
    # Weak
    {
        "role": "software_developer",
        "question_id": "software_developer_fresher_4",
        "tier": "weak",
        "answer_text": "Code was throwing NullPointerException in production. I didn't know where it came from so I put console.log everywhere and restarted the server. Then I saw one variable was null so I put an if condition if not null and it worked."
    },
    {
        "role": "software_developer",
        "question_id": "software_developer_1-3_years_5",
        "tier": "weak",
        "answer_text": "In PR review I check if variable names are meaningful and if indentation is proper. If everything looks clean and test cases are green, I just click approve."
    },
    {
        "role": "software_developer",
        "question_id": "software_developer_1-3_years_6",
        "tier": "weak",
        "answer_text": "Microservices are always better because Netflix and Google use microservices. Monolith is old technology and very slow, so every modern company should only use microservices with Docker and Kubernetes."
    },
    # Off-topic
    {
        "role": "software_developer",
        "question_id": "software_developer_fresher_3",
        "tier": "off-topic",
        "answer_text": "Actually I assembled my own gaming PC last year with RTX 4070 graphic card and AMD Ryzen 7 processor. I had to buy a liquid cooler and 32GB DDR5 RAM because Cyberpunk 2077 was overheating the CPU. Now it runs at constant 120 FPS on ultra settings with ray tracing enabled."
    },
    {
        "role": "software_developer",
        "question_id": "software_developer_1-3_years_3",
        "tier": "off-topic",
        "answer_text": "Actually in our apartment society we had a big dispute regarding cricket playing in the basement parking lot because someone broke the windshield of a Honda City. We organized a general body meeting with the secretary and passed a resolution to construct a net cricket pitch on the terrace."
    },
    {
        "role": "software_developer",
        "question_id": "software_developer_fresher_6",
        "tier": "off-topic",
        "answer_text": "I really love cooking North Indian food, especially Butter Chicken and Dal Makhani. The secret is slow simmering the gravy with butter and kasuri methi for at least 45 minutes. My roommates in Koramangala always ask me to cook on Sunday evenings."
    }
]

def load_question_map() -> Dict[str, str]:
    """Loads all questions from data/questions/*.yaml and maps canonical question_id -> question_text."""
    q_map = {}
    for fn in ["customer_support.yaml", "sales_executive.yaml", "software_developer.yaml"]:
        path = os.path.join(QUESTIONS_DIR, fn)
        with open(path, "r", encoding="utf-8") as f:
            y = yaml.safe_load(f)
        role_key = fn[:-5]
        for level in ["fresher", "1-3 years", "senior"]:
            norm_level = level.replace(" ", "_")
            questions = y.get("levels", {}).get(level, {}).get("main_questions", [])
            for idx, q_text in enumerate(questions, 1):
                canonical_id = f"{role_key}_{norm_level}_{idx}"
                q_map[canonical_id] = q_text
    return q_map

def main():
    q_map = load_question_map()

    # Validate that every answer's question_id exists in the bank
    for item in ANSWERS_DATA:
        qid = item["question_id"]
        assert qid in q_map, f"Unknown question_id: {qid}"
        item["question_text"] = q_map[qid]

    assert len(ANSWERS_DATA) == 36, f"Expected 36 answers, got {len(ANSWERS_DATA)}"

    # Deterministic shuffle to blind the human evaluator
    rng = random.Random(20261103)
    shuffled_items = list(ANSWERS_DATA)
    rng.shuffle(shuffled_items)

    os.makedirs(GOLDEN_DIR, exist_ok=True)

    human_csv_path = os.path.join(GOLDEN_DIR, "for_human_scoring_v2.csv")
    key_csv_path = os.path.join(GOLDEN_DIR, "answer_key_DO_NOT_OPEN.csv")

    with open(human_csv_path, "w", newline="", encoding="utf-8") as f_human, \
         open(key_csv_path, "w", newline="", encoding="utf-8") as f_key:

        writer_human = csv.writer(f_human)
        writer_key = csv.writer(f_key)

        writer_human.writerow([
            "row_id",
            "role",
            "question_text",
            "answer_text",
            "relevance_1_5",
            "depth_1_5",
            "structure_1_5",
            "professionalism_1_5"
        ])

        writer_key.writerow(["row_id", "tier"])

        for idx, item in enumerate(shuffled_items, 1):
            row_id = f"row_{idx:02d}"
            writer_human.writerow([
                row_id,
                item["role"],
                item["question_text"],
                item["answer_text"],
                "",  # blank
                "",  # blank
                "",  # blank
                ""   # blank
            ])

            writer_key.writerow([row_id, item["tier"]])

    print(f"Generated {len(shuffled_items)} rows:")
    print(f"  Human scoring sheet: {human_csv_path}")
    print(f"  Answer key:          {key_csv_path}")

if __name__ == "__main__":
    main()
