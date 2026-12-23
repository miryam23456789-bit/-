
# HomeMind AI – User Scenarios

## Scenario 1 – Find a Single Furniture Item

- User: A customer looking for furniture.
- Trigger: The customer needs a specific item within a limited budget.
- Steps: Enter the furniture type and maximum budget. The application searches the catalog and filters the results.
- Result: A matching product within budget, or a clear message if no match exists.
- Course stage: Module 2 – Initial MVP.

Original baseline test cases (demo catalog):

| Input | Expected output |
|---|---|
| Sofa, 1000 NIS | Modern Sofa – 700 NIS |
| Rug, 200 NIS | Modern Rug – 150 NIS |
| Sofa, 300 NIS | No matching item |

## Scenario 2 – Understand Natural Language

- User: A customer looking for furniture.
- Trigger: The customer wants to describe their needs freely.
- Steps: Send a request in natural language. The system extracts the furniture category, budget and preferences.
- Result: A relevant response or a clarification question when information is missing.
- Course stage: Module 3 – LLM and structured output.

## Scenario 3 – Update Preferences

- User: A customer continuing an existing conversation.
- Trigger: The customer changes their budget or preferences.
- Steps: Send an updated requirement without repeating previous information.
- Result: The system updates the relevant requirement and preserves unchanged preferences.
- Course stage: Module 3 – Multi-turn conversation.

## Scenario 4 – Retrieve Furniture Products

- User: A customer looking for suitable furniture.
- Trigger: The customer requests one or more products.
- Steps: The LLM selects a search tool. Ordinary code retrieves and filters products from the catalog.
- Result: Catalog-based products with prices and available purchasing references.
- Course stage: Module 4 – Tool calling.

## Scenario 5 – Receive Interior Design Advice

- User: A customer seeking design guidance.
- Trigger: The customer asks about colors, lighting, furniture or room layout.
- Steps: The system retrieves relevant information from its design knowledge base and uses it to generate an answer.
- Result: Design advice grounded in retrieved information.
- Course stage: Module 5 – RAG.

## Scenario 6 – Generate a Living Room Design Plan

- User: A customer redesigning a living room.
- Trigger: The customer wants a coordinated design within a specified budget.
- Steps: Describe preferences and optionally upload a room photo. The agent retrieves design knowledge, searches the catalog, selects products, validates the budget and generates a conceptual visualization when possible.
- Result: A structured design plan containing products, prices, remaining budget and an optional visualization.
- Course stage: Module 6 – Agent loop.

## Scenario 7 – Modify an Existing Design Plan

- User: A customer reviewing an existing design plan.
- Trigger: The customer dislikes one of the selected products.
- Steps: Request a replacement for that product. The application searches for an alternative within the remaining budget.
- Result: The selected product is replaced while other selections remain unchanged. The budget is recalculated and the visualization is updated when requested.
- Course stage: Modules 3, 4 and 6.
- Status: Requires implementation improvements and verification.

## General Acceptance Criteria

- Product information must come from the catalog.
- Selected products must not exceed the total budget.
- Missing information must be handled transparently.
- Tool failures must produce understandable responses.
- Conceptual visualizations must not be presented as exact product images or verified room measurements.
