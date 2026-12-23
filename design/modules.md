
# HomeMind AI – Module Design

## 1. Architecture

The application is divided into Python modules with separate
responsibilities. AI is used for language understanding, design
reasoning, semantic retrieval and image generation. Ordinary code
is used for product retrieval, data validation and budget calculations.

## 2. Modules and Responsibilities

| Module | Responsibility |
|---|---|
| main.py | Application entry point. |
| ui.py | Gradio interface, user interaction and display of results. |
| chat.py | Initial structured request parsing and result formatting. |
| catalog.py | Basic product catalog and item type normalization. |
| matcher.py | Deterministic single-product budget matching. |
| llm.py | LLM requests, conversation history, structured output, tool execution coordination and agent loop. |
| tools.py | Product retrieval, filtering, scoring and bundle selection. |
| rag.py | Knowledge loading, vector database management and semantic retrieval. |
| visualizer.py | Room image preparation and conceptual visualization generation. |
| design_plan.py | Structured design plan, product data, budget validation and palette representation. |

## 3. Main Module Interfaces

### main.py

- `main() -> None`
  Starts the application.

### ui.py

- `launch()`
  Creates and launches the Gradio interface.

### chat.py

- `SearchRequest`
  Represents a furniture search request.
- `parse_search_request(user_text)`
  Parses the initial structured input format.
- `format_match_result(match)`
  Converts a matching result into readable text.

### catalog.py

- `Product`
  Represents a catalog product.
- `normalize_item_type(item_type)`
  Converts item names into supported categories.
- `search_by_item_type(item_type)`
  Returns products matching the requested category.

### matcher.py

- `MatchResult`
  Represents the result of a product match.
- `find_one_within_budget(products, max_budget)`
  Selects a matching product within the specified budget.

### llm.py

- `FurnitureRequest`
  Structured representation of a furniture request.
- `FurnitureAnalyzer.analyze(user_text)`
  Analyzes natural-language requests.
- `FurnitureAnalyzer.get_history()`
  Provides conversation history.
- `design_reply(user_text, history, image_tool, plan_sink)`
  Handles text-based design conversations.
- `design_reply_with_image(user_text, image_path, history, image_tool, plan_sink)`
  Handles conversations with image input.
- `agent_loop(client, messages, image_tool, plan_sink)`
  Coordinates iterative model decisions and tool calls.
- `execute_design_tool(tool_name, arguments)`
  Dispatches requested design tools.

### tools.py

- `search_furniture(...)`
  Searches for a furniture item within budget.
- `search_bundle(...)`
  Searches for a coordinated product bundle.
- `search_saved_catalog(item_types, max_budget, style)`
  Searches the saved product catalog.
- `search_online_products(...)`
  Retrieves online product candidates.
- `search_online_bundle(...)`
  Retrieves online product bundles.

### rag.py

- `Chunk`
  Represents a knowledge document segment.
- `load_chunks()`
  Loads knowledge segments.
- `offline_stage()`
  Builds the knowledge index.
- `retrieve_chunks(query)`
  Retrieves relevant knowledge segments.
- `normalize_query(query)`
  Prepares a query for semantic retrieval.
- `online_stage(query)`
  Demonstrates retrieval and answer generation.

### visualizer.py

- `prepare_room_image(image_path)`
  Prepares an uploaded room image.
- `generate_room_design(room_bytes, prompt, products)`
  Generates a conceptual design visualization.
- `VisualizationError`
  Represents visualization failures.

### design_plan.py

- `PlanProduct`
  Represents a selected product.
- `DesignPlan`
  Represents a structured design plan.
- `DesignPlan.total`
  Represents the total selected product cost.
- `DesignPlan.remaining`
  Represents the remaining budget.
- `DesignPlan.validate_plan()`
  Validates the plan.
- `DesignPlan.from_tool(...)`
  Constructs plan data from tool results.
- `update_palette(plan)`
  Updates the plan's palette information.

## 4. Data Sources

- Basic demonstration catalog in catalog.py.
- Saved product data in product_catalog.json.
- Interior design documents in knowledge/.
- Local ChromaDB vector index.
- External AI services accessed through APIs.

## 5. Initial Scenario

The original MVP scenario searches for a single furniture
item within a maximum budget.

Original participating modules:

UI, Chat, Catalog and Matcher.

This scenario established the initial interfaces before
introducing LLM-based processing.

## 6. Current Design Workflow

1. The user provides a request and optionally a room image.
2. The UI forwards the request to the LLM component.
3. The LLM interprets preferences and selects relevant tools.
4. Product tools retrieve and filter catalog data.
5. RAG provides relevant interior design knowledge.
6. The application validates product costs and budget limits.
7. The visualization component may generate a room concept.
8. Structured design information is displayed through the UI.

The agent may choose different tool sequences according
to the user's request.

## 7. Design Principles

- Keep module responsibilities clear.
- Use ordinary code for deterministic calculations.
- Ground product information in the catalog.
- Keep external API credentials outside version control.
- Test existing scenarios after changes.
- Update design documents before major implementation changes.

## 8. Verification and Open Issues

- The original search workflow remains active through the _search function in ui.py, using chat.py, catalog.py and matcher.py. Runtime testing is still required.
- Review responsibilities within llm.py, tools.py and ui.py.
- Review the separation between design data and presentation.
- Verify budget enforcement across all product search paths.
- Verify preservation of unchanged products during revisions.
- Verify error handling and agent stopping conditions.
- Run scenario-based and automated regression tests.

This document describes the current module inventory and
intended responsibilities. Detailed runtime behavior and
acceptance criteria require further verification.
