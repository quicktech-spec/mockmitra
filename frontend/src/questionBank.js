/**
 * Question Bank for AI Voice Mock Interviewer
 * Sourced directly from data/questions/sales_executive.yaml and software_developer.yaml
 * Includes English and natural conversational Hinglish versions for fresher, 1-3 years, and senior levels.
 */

export const QUESTION_BANK = {
  'Sales Executive': {
    'fresher': {
      'English': [
        "Welcome to your interview. To start, please introduce yourself and tell me what draws you to a career in sales.",
        "What approach would you take to pitch our product or service to a potential client who has never heard of us?",
        "How do you handle rejection when a prospective customer says 'No' immediately after your initial greeting?",
        "Can you describe a situation where you had to persuade someone to agree with your point of view?",
        "How do you prioritize your daily tasks when you have multiple leads to follow up on simultaneously?",
        "Tell me about a time you worked towards achieving a challenging target, academic or personal."
      ],
      'Hinglish': [
        "Welcome to your interview! Pehle aap apna introduction dein aur batayein ki aap sales mein apna career kyu banana chahte hain?",
        "Agar kisi aise prospective client ko pitch karna ho jisne hamare bare mein kabhi nahi suna, toh aapka initial approach kya hoga?",
        "Jab koi prospect call ya greeting ke turant baad 'No' bol de, toh aap us rejection ko kaise handle karte hain?",
        "Kya aap koi aisi situation bata sakte hain jahan aapne kisi ko convince ya persuade kiya ho?",
        "Jab aapke paas multiple leads ek saath follow up ke liye hon, toh aap apne daily tasks ko kaise prioritize karte hain?",
        "Kisi aise target ke baare mein batayein jo achieve karna kaafi challenging tha, academic ya personal."
      ],
      'closing': {
        'English': "Thank you for answering all the questions. That concludes our interview session today. Best of luck!",
        'Hinglish': "Bahut badhiya, aapne saare questions ke answers diye. Hamara interview session yahan complete hota hai. All the best!"
      }
    },
    '1-3 years': {
      'English': [
        "Hello! Welcome to the interview. Could you briefly summarize your sales background and the typical deal sizes you've managed?",
        "Walk me through your typical sales discovery process. How do you uncover a customer's genuine business pain points?",
        "Describe a challenging deal where the client was strongly inclined towards a competitor. How did you differentiate and close?",
        "Tell me about a time you handled a difficult customer who was frustrated with delays or pricing.",
        "How do you manage your pipeline to ensure you consistently meet or exceed your monthly quotas?",
        "Share an example where you successfully negotiated terms and closed a deal without giving steep discounts."
      ],
      'Hinglish': [
        "Hello! Welcome to the interview. Aap apne sales background aur typical deal sizes ke baare mein briefly batayein jo aapne manage kiye hain.",
        "Aapka typical sales discovery process kya rehta hai? Customer ke genuine pain points aap kaise uncover karte hain?",
        "Kisi aisi challenging deal ke baare mein batayein jahan client competitor ki taraf inclined tha. Aapne hamare product ko kaise differentiate karke deal close ki?",
        "Aapne kabhi kisi frustrated ya difficult customer ko kaise handle kiya jo pricing ya delay ko lekar upset tha?",
        "Monthly quotas consistently meet karne ke liye aap apna sales pipeline kaise manage aur track karte hain?",
        "Koi real-world example share karein jahan bina heavy discount diye aapne successfully negotiate karke deal close ki ho."
      ],
      'closing': {
        'English': "Thank you for your thoughtful responses. We have completed all the interview questions today. Best of luck!",
        'Hinglish': "Thank you so much! Aapne saare questions complete kar liye hain. Hamara interview yahan conclude hota hai. Best of luck!"
      }
    },
    'senior': {
      'English': [
        "Welcome! To begin, please give an overview of your enterprise sales experience, quota attainment, and the industries you've serviced.",
        "How do you approach multi-stakeholder enterprise sales cycles where procurement, IT, and executive sponsors have conflicting priorities?",
        "Tell me about the largest or most complex deal you led. What was your strategy from discovery to contracting?",
        "How do you mentor junior account executives and establish predictable forecasting across a territory?",
        "Describe a scenario where a major client threatened to churn due to service disruption. How did you turn the situation around?",
        "What methodologies (e.g. MEDDPICC, Challenger) do you actively use to qualify enterprise opportunities early?"
      ],
      'Hinglish': [
        "Welcome! Shuru karne ke liye, apne enterprise sales experience, quota history aur target industries ka ek overview dijiye.",
        "Multi-stakeholder enterprise deals mein jahan procurement, IT aur executive leadership ke conflicting goals hote hain, aap alignment kaise late hain?",
        "Aapki ab tak ki sabse complex ya high-value deal kaunsi rahi hai? Discovery se contracting tak aapki strategy kya thi?",
        "Aap junior account executives ko kaise mentor karte hain aur apne territory mein predictable revenue forecasting kaise ensure karte hain?",
        "Kisi aise scenario ke baare mein batayein jahan client churn hone wala tha. Aapne situation ko kaise turn around kiya?",
        "Enterprise opportunities ko early qualify karne ke liye aap kaunsi specific sales methodology use karte hain?"
      ],
      'closing': {
        'English': "Thank you for sharing your enterprise sales insights. That brings us to the end of our interview. Best of luck!",
        'Hinglish': "Apne enterprise insights share karne ke liye shukriya. Hamara interview yahan complete hota hai. All the best!"
      }
    }
  },
  'Software Developer': {
    'fresher': {
      'English': [
        "Welcome to your technical interview! To begin, please introduce yourself and tell me about your primary programming languages and academic projects.",
        "Can you explain the core concepts of Object-Oriented Programming and how you've applied them in a recent project?",
        "What is the difference between a process and a thread, and when would you use multithreading?",
        "Walk me through how a web browser resolves an address and displays a page when you type a URL.",
        "Tell me about a challenging bug you encountered in your code and how you methodically debugged it.",
        "How do you explain the difference between a relational SQL database and a NoSQL database to someone non-technical?"
      ],
      'Hinglish': [
        "Technical interview mein welcome! Pehle aap apna introduction dein aur batayein aapke primary programming languages aur projects ke baare mein.",
        "Object-Oriented Programming ke core concepts kya hain aur aapne unhe kisi recent project mein kaise apply kiya?",
        "Process aur thread mein basic difference kya hai, aur multithreading kab use karni chahiye?",
        "Jab hum browser mein URL type karte hain, toh page load hone tak backend aur network mein kya kya steps hote hain?",
        "Kisi aise tricky bug ke baare mein batayein jo aapne solve kiya ho, aur aapka debugging approach kya tha?",
        "Ek non-technical person ko aap SQL aur NoSQL database ka difference kaise explain karenge?"
      ],
      'closing': {
        'English': "Thank you for answering all the technical questions today. That concludes our interview session. Best of luck!",
        'Hinglish': "Great job! Aapne saare technical questions answer kar liye hain. Session yahan complete hota hai. All the best!"
      }
    },
    '1-3 years': {
      'English': [
        "Hello and welcome! Please give me a brief overview of your professional software engineering experience, tech stack, and primary responsibilities.",
        "How do you design scalable REST APIs, and what best practices do you follow for versioning, error handling, and security?",
        "Describe a time you noticed a severe database performance issue or slow query. What tools and indexing strategies did you use to optimize it?",
        "Tell me about a time you handled a critical production incident or memory leak. What was your diagnosis and post-mortem process?",
        "How do you handle ambiguous or rapidly changing requirements from product stakeholders during an active sprint?",
        "Walk me through how you conduct code reviews and what specific code quality or architectural patterns you look for."
      ],
      'Hinglish': [
        "Hello and welcome! Apne professional software engineering background, tech stack aur key responsibilities ka ek brief overview dijiye.",
        "Scalable REST APIs design karte waqt aap versioning, error handling aur security ke kaun se best practices follow karte hain?",
        "Kabhi slow database queries ya performance bottleneck face kiya? Aapne use diagnose aur optimize karne ke liye kya strategy use ki?",
        "Production mein kisi critical incident ya issue ko solve karne ka experience share karein. Aapka root-cause analysis kya tha?",
        "Jab sprint ke beech mein product requirements change ya unclear hoti hain, toh aap use engineering perspective se kaise handle karte hain?",
        "Aap code reviews kaise conduct karte hain aur clean code ya architecture ke liye kin patterns par focus karte hain?"
      ],
      'closing': {
        'English': "Thank you for the thorough discussion on your engineering experience. That concludes our technical interview. Best of luck!",
        'Hinglish': "Engineering discussion ke liye thank you. Hamara technical interview complete ho chuka hai. Best of luck!"
      }
    },
    'senior': {
      'English': [
        "Welcome! To begin, please summarize your experience in leading engineering initiatives, architectural design, and system scalability.",
        "How do you approach designing distributed systems for high availability, fault tolerance, and eventual consistency?",
        "Tell me about a major architectural migration you spearheaded. How did you minimize downtime and manage technical debt?",
        "How do you establish engineering standards, test automation rigor, and CI/CD pipelines across cross-functional teams?",
        "Describe a scenario where you had to make a tough architectural tradeoff under tight business constraints.",
        "What is your philosophy on observability, distributed tracing, and capacity planning for mission-critical services?"
      ],
      'Hinglish': [
        "Welcome! Apne engineering leadership, architectural design aur distributed systems experience ka ek summary dijiye.",
        "High availability aur eventual consistency ke liye distributed architecture design karte waqt aap kin tradeoffs ko balance karte hain?",
        "Kisi major architectural migration ke baare mein batayein jo aapne lead ki ho. Zero downtime aur tech debt ko kaise manage kiya?",
        "Cross-functional teams ke beech engineering quality, test automation aur CI/CD pipelines ke standard kaise establish karte hain?",
        "Kisi tough architectural tradeoff ka example dijiye jahan tight deadlines ya business constraints ke under decision lena pada.",
        "Production observability, distributed tracing aur capacity planning ke liye aapka framework kya hai?"
      ],
      'closing': {
        'English': "Thank you for the deep technical conversation. That completes our senior engineering interview. Best of luck!",
        'Hinglish': "Deep technical insights ke liye thank you. Senior engineering round yahan complete hota hai. All the best!"
      }
    }
  },
  'Customer Support': {
    'fresher': {
      'English': [
        "Welcome to your interview! To begin, please introduce yourself and tell me what motivates you to work in customer support.",
        "How do you handle an upset or angry customer who is complaining about a delayed delivery or defective product?",
        "What steps do you take when you do not know the answer to a customer's technical question immediately?",
        "Can you describe a situation where you had to explain a complex policy or technical issue in simple, friendly terms?",
        "How do you maintain patience, empathy, and professionalism during repetitive or high-volume customer interactions?",
        "If a customer insists on speaking to a manager even after you offered a viable solution, how would you respond?"
      ],
      'Hinglish': [
        "Customer support interview mein aapka welcome! Pehle aap apna introduction dein aur batayein ki aap customer support mein kyu aana chahte hain?",
        "Kisi upset ya gusse wale customer ko aap kaise handle karte hain jo service ya delivery ko lekar complain kar raha ho?",
        "Jab aapko kisi customer ke sawal ka answer turant nahi pata hota, toh aap kya steps lete hain?",
        "Kya aap koi aisi situation bata sakte hain jahan aapne kisi complex policy ko aasan shabdon mein explain kiya ho?",
        "High volume calls ya repetitive queries ke dauran aap patience aur empathy kaise maintain karte hain?",
        "Agar koi customer continuously manager se baat karne ki zid kare, toh aap professionally kaise respond karenge?"
      ],
      'closing': {
        'English': "Thank you for sharing your customer support approach. That concludes our interview today. Best of luck!",
        'Hinglish': "Customer support insights share karne ke liye shukriya. Interview yahan complete hota hai. All the best!"
      }
    },
    '1-3 years': {
      'English': [
        "Hello and welcome! Could you please give an overview of your customer support experience, channels handled, and primary metrics?",
        "Walk me through how you de-escalate a deeply frustrated customer who threatens to cancel their account or leave a negative review.",
        "How do you prioritize and triage urgent support tickets when your queue spikes during a major product outage?",
        "Describe a time you identified a recurring product bug or documentation gap based on customer tickets and collaborated with the product team to resolve it.",
        "How do you consistently maintain high Customer Satisfaction (CSAT) and First Contact Resolution (FCR) rates under strict SLA targets?",
        "When a customer reports an intermittent issue that you cannot replicate on your end, what structured troubleshooting steps do you follow?"
      ],
      'Hinglish': [
        "Hello and welcome! Apne customer support experience, support channels aur core performance metrics ka ek overview dijiye.",
        "Kisi deeply frustrated customer ko aap kaise de-escalate karte hain jo subscription cancel karne ki warning de raha ho?",
        "Major product outage ke time jab ticket queue achanak spike ho jaye, toh aap tickets ko kaise prioritize aur triage karte hain?",
        "Customer tickets ke basis par kisi recurring bug ko identify karke product team ke saath resolve karane ka experience share karein.",
        "Strict SLA targets ke under aap high CSAT aur First Contact Resolution (FCR) kaise maintain karte hain?",
        "Jab koi intermittent issue customer report kare jo replicate na ho raha ho, toh aapka troubleshooting approach kya hota hai?"
      ],
      'closing': {
        'English': "Thank you for sharing your customer success and problem resolution experience. That concludes our session. Best of luck!",
        'Hinglish': "Apne detailed experiences share karne ke liye thank you. Hamara customer support round yahan conclude hota hai. Best of luck!"
      }
    },
    'senior': {
      'English': [
        "Welcome! To begin, please summarize your customer support leadership experience, operations management, and key SLA achievements.",
        "How do you design omnichannel escalation workflows and SLA monitoring systems for high-volume support operations?",
        "Tell me about a time you managed customer communication and crisis containment during a critical, multi-hour platform downtime.",
        "How do you analyze CSAT, Net Promoter Score (NPS), and ticket telemetry to identify systemic customer pain points?",
        "Describe your approach to implementing self-service help centers, chatbots, or automated workflows to deflect common tier-1 tickets.",
        "What strategies do you use to continuously improve team response quality, reduce burnout, and uphold quality assurance rubrics?"
      ],
      'Hinglish': [
        "Welcome! Apne support leadership, operations management aur key SLA metrics ka ek summary dijiye.",
        "High-volume support operations ke liye aap omnichannel escalation matrix aur SLA tracking workflows kaise design karte hain?",
        "Platform downtime ke dauran customer crisis communication aur containment manage karne ka experience batayein.",
        "Systemic user pain points identify karne ke liye aap CSAT, NPS aur ticket telemetry ko kaise analyze karte hain?",
        "Tier-1 tickets deflect karne ke liye self-service help centers aur automated chatbots implement karne ka aapka approach kya hai?",
        "Support team ki response quality improve karne aur burnout reduce karne ke liye aap kin QA strategies par focus karte hain?"
      ],
      'closing': {
        'English': "Thank you for the deep operational conversation. That completes our senior customer support interview. Best of luck!",
        'Hinglish': "Operational insights share karne ke liye thank you. Senior support interview yahan complete hota hai. All the best!"
      }
    }
  }
};

/**
 * Returns the list of 6 questions and closing text for the chosen configuration.
 * Never borrows questions from a different role.
 */
export function getQuestionsForInterview(role, level, language) {
  const cleanRole = (role || '').trim();
  const roleBank = QUESTION_BANK[cleanRole];
  
  if (!roleBank) {
    // Generate role-specific general questions specifically for this role - NEVER default to another role
    return {
      questions: [
        `Welcome to your interview for ${cleanRole}. To start, please introduce yourself and summarize your professional journey.`,
        `What key methodologies, tools, and quality practices do you follow to ensure high performance as a ${cleanRole}?`,
        `Describe a challenging situation or high-pressure obstacle you resolved in your work related to ${cleanRole}.`,
        `Tell me about a time you handled a difficult stakeholder or disagreement regarding a work requirement.`,
        `How do you stay updated with industry developments and continuously upgrade your skills in ${cleanRole}?`,
        `Thank you for your responses today. Do you have any questions for me regarding this ${cleanRole} position?`
      ],
      totalQuestions: 6,
      closing: `Thank you for sharing your experience as a ${cleanRole}. Best of luck!`
    };
  }

  const levelBank = roleBank[level] || roleBank['1-3 years'] || roleBank['fresher'] || Object.values(roleBank)[0];
  const langKey = language === 'Hinglish' ? 'Hinglish' : 'English';
  
  const questions = levelBank[langKey] || levelBank['English'] || [];
  const closing = levelBank.closing ? (levelBank.closing[langKey] || levelBank.closing['English']) : `Interview for ${cleanRole} completed.`;

  return {
    questions,
    totalQuestions: questions.length,
    closing
  };
}
