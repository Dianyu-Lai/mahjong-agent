\# AGENTS.md



\## Project Goal



This project is a real-time Japanese riichi mahjong assistant based on Mortal.



The final goal is to build a local real-time mahjong table analysis tool that can:



1\. Track the current table state from mjai events.

2\. Analyze hand efficiency, shanten, ukeire, and dangerous tiles.

3\. Call Mortal as an external decision engine.

4\. Provide real-time decision suggestions.

5\. Later support replay review and training question generation.



\## Core Architecture



Do not build a LangChain-style LLM agent.



The core agent is a deterministic backend decision coordinator:



```text

TableState

&#x20; -> RuleAnalyzer

&#x20; -> MortalClient

&#x20; -> RealtimeAgent

&#x20; -> AnalysisResult

&#x20; -> UI

```



Mortal is only one decision engine. It is not the whole application.



\## Technical Direction



Use Python first for the backend core.



Preferred stack:



\* Python 3.11+

\* pytest

\* pydantic or dataclasses

\* FastAPI later

\* SQLite later

\* React + TypeScript later

\* Tauri later



The first priority is not UI and not Mortal integration.



The first priority is:



```text

mjai event -> TableState.update(event) -> correct internal game state

```



\## Module Boundaries



Keep these layers separate:



```text

protocol/     mjai event and tile definitions

state/        PlayerState and TableState

rules/        shanten, ukeire, agari, scoring, danger analysis

engines/      Mortal and mjai-reviewer subprocess wrappers

agent/        decision coordination and explanation

services/     API-facing orchestration

sources/      replay, manual input, live platform adapters

ui/           frontend only

```



Do not mix UI logic into state classes.



Do not mix Mortal logic into TableState.



Do not mix platform-specific logic into the core state system.



\## Mortal Integration Rule



Mortal should be called as an external subprocess through a clear boundary such as JSONL stdin/stdout.



Do not copy Mortal source code into this project.



Do not tightly couple Mortal internals with our own state classes.



\## Development Priority



Implement in this order:



1\. Tile representation

2\. mjai event model

3\. PlayerState

4\. TableState

5\. TableState.update(event)

6\. replay tests

7\. shanten

8\. ukeire

9\. Mortal subprocess wrapper

10\. RealtimeAgent

11\. UI

12\. live platform adapters

13\. replay review

14\. training system



\## Coding Rules



\* Keep code modular and readable.

\* Prefer simple implementations over over-engineering.

\* Add pytest tests for all core state transitions.

\* Unsupported mjai events should not crash the program.

\* Use clear TODO comments for incomplete event support.

\* Maintain deterministic behavior in the core state and rules layers.

\* Do not introduce LangChain unless explicitly requested for a later natural-language explanation layer.

\* Do not implement features outside the current task file.



\## Current Development Principle



Always follow `docs/CURRENT\_TASK.md` for the current coding task.



If `docs/CURRENT\_TASK.md` conflicts with this file, ask for clarification before making large changes.



