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
  }
};

/**
 * Returns the list of 6 questions and closing text for the chosen configuration.
 */
export function getQuestionsForInterview(role, level, language) {
  const roleBank = QUESTION_BANK[role] || QUESTION_BANK['Sales Executive'];
  const levelBank = roleBank[level] || roleBank['1-3 years'] || roleBank['fresher'];
  const langKey = language === 'Hinglish' ? 'Hinglish' : 'English';
  
  const questions = levelBank[langKey] || levelBank['English'];
  const closing = levelBank.closing ? (levelBank.closing[langKey] || levelBank.closing['English']) : "Interview completed.";

  return {
    questions,
    totalQuestions: questions.length,
    closing
  };
}
