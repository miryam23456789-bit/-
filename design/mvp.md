
# HomeMind AI – MVP

## Pain

Redesigning a living room within a limited budget requires time-consuming product research and coordination between furniture, colors, styles and prices.

## Product

A dedicated AI assistant that helps private customers redesign a living room within a defined budget.

The user describes their preferences and may upload a room photograph. The application builds a structured design plan containing selected products, prices, purchasing references and a conceptual visualization when a room photo is available.

The user can request changes while retaining the relevant parts of the existing plan.

## Features and AI Engineering Techniques

| Feature | Technique |
|---|---|
| Understanding user preferences and budget | LLM call, structured output |
| Remembering preferences and previous requests | Multi-turn conversation |
| Analyzing room photographs | Multimodal input |
| Retrieving interior design guidelines | RAG |
| Retrieving products from the saved catalog | Tool calling, ordinary code |
| Selecting a coordinated product bundle | LLM, tool calling, ordinary code |
| Calculating and validating the total budget | Deterministic code |
| Choosing and executing relevant actions | Agent loop |
| Generating a conceptual room visualization | Specialized image generation model |
| Maintaining and updating the design plan | Structured data, ordinary code |

## Success Criteria

- Selected products are relevant to user preferences.
- Total product cost does not exceed the defined budget.
- Product information is grounded in the catalog.
- Relevant preferences and unchanged selections are preserved across conversation turns.
- The application produces a usable design plan and purchasing list.
- Missing information and tool failures are handled transparently.

## Scope and Limitations

The MVP focuses on living rooms and uses a saved product catalog. Prices and availability are not verified in real time. Visualizations are conceptual and do not guarantee exact product appearance or physical fit.

Second-hand integration, real-time shopping, PDF export and advanced room measurements are outside the current MVP scope.
