from src.llm import FurnitureAnalyzer, FurnitureAnalysisError

analyzer = FurnitureAnalyzer()

for turn in range(10):

    user_text = input("\nYou: ").strip()

    if user_text.lower() == "exit":
        break

    if not user_text:
        continue

    try:
        result = analyzer.analyze(user_text)

    except FurnitureAnalysisError as error:
        print("Error:", error)
        continue

    if result.intent == "unrelated":
        print("HomeMind AI: I can help you with furniture search and home design.")
        continue

    if result.item_type == "unsupported":
        print("HomeMind AI: This furniture type is not supported.")

    elif result.item_type == "missing":
        print("HomeMind AI: What furniture are you looking for?")

    elif result.max_budget is None:
        print("HomeMind AI: What is your maximum budget?")

    else:
        print("HomeMind AI: Ready to search!")
        print("Furniture:", result.item_type)
        print("Budget:", result.max_budget)

    if analyzer.last_total_tokens is not None:
        print("Total tokens:", analyzer.last_total_tokens)

print("Conversation ended.")