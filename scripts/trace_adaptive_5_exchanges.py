import sys, os
sys.path.insert(0, os.path.abspath("."))
from backend.interview.engine import InterviewEngine
from backend.config import load_settings

def main():
    settings = load_settings()
    engine = InterviewEngine(session_id='trace_adaptive_test', role='Customer Support', level='1-3 years', language='en', settings=settings)
    engine.start_interview()

    print(f"{'Exchange':<10} | {'Fixture Spoken':<15} | {'Score/100':<10} | {'Band':<6} | {'Current Diff':<13} | {'Next Diff':<10} | {'Rule Applied':<30}")
    print("-" * 105)

    # Warmup
    engine.process_candidate_turn("Hi, I am ready for the interview.")

    exchanges = [
        ("Q1 (Strong)", "When handling an upset customer, I listen actively without interrupting, validate their frustration, and take complete ownership. I check our ticket history and system logs to identify the root cause, provide a transparent resolution timeline, and follow up within one hour.", "I take full responsibility, coordinate with vendor engineering, and communicate progress every 30 minutes."),
        ("Q2 (Weak)", "I don't know, customers are angry all the time, so I just tell them company policy says no refunds and ask them to call back later.", "Company policy is company policy, nothing else I can do."),
        ("Q3 (Mediocre)", "I apologize to the customer for the inconvenience and tell them I will try my best to help them.", "I will try to find a supervisor if they are available."),
        ("Q4 (Offtopic)", "On weekends, I really enjoy playing cricket with my friends in the park and cooking Italian pasta for dinner.", "I prefer bowling rather than batting."),
        ("Q5 (Strong)", "When handling an upset customer, I listen actively without interrupting, validate their frustration, and take complete ownership. I check our ticket history and system logs to identify the root cause, provide a transparent resolution timeline, and follow up within one hour.", "I document everything in our knowledge base.")
    ]

    for label, main_a, cross_a in exchanges:
        cur_d = engine.current_difficulty
        # Answer main
        engine.process_candidate_turn(main_a)
        # Answer cross
        engine.process_candidate_turn(cross_a)
        dec = engine.last_decision
        next_d = engine.current_difficulty
        
        rule = f"{dec.band}: diff {cur_d} -> {next_d} ({dec.action})"
        print(f"{label:<10} | {'Answered':<15} | {dec.score_100:<10.1f} | {dec.band:<6} | {cur_d:<13} | {next_d:<10} | {rule:<30}")

if __name__ == "__main__":
    main()
