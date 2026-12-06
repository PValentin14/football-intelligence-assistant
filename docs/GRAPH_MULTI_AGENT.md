# Graphe multi-agent

Généré par `python multi_agent.py --mermaid`. Chaque agent reprend le graphe de graph_agent.py (llm, tools, verify) avec ses consignes et ses outils.

```mermaid
---
config:
  flowchart:
    curve: linear
---
graph TD;
	__start__([<p>__start__</p>]):::first
	router(router)
	__end__([<p>__end__</p>]):::last
	__start__ --> router;
	router -.-> documents\3a__start__;
	router -.-> live\3a__start__;
	router -.-> mixed\3a__start__;
	documents\3a__end__ --> __end__;
	live\3a__end__ --> __end__;
	mixed\3a__end__ --> __end__;
	subgraph documents
	documents\3a__start__(<p>__start__</p>)
	documents\3allm(llm)
	documents\3atools(tools)
	documents\3averify(verify)
	documents\3a__end__(<p>__end__</p>)
	documents\3a__start__ --> documents\3allm;
	documents\3allm -.-> documents\3a__end__;
	documents\3allm -.-> documents\3atools;
	documents\3allm -.-> documents\3averify;
	documents\3atools --> documents\3allm;
	documents\3averify --> documents\3a__end__;
	end
	subgraph live
	live\3a__start__(<p>__start__</p>)
	live\3allm(llm)
	live\3atools(tools)
	live\3averify(verify)
	live\3a__end__(<p>__end__</p>)
	live\3a__start__ --> live\3allm;
	live\3allm -.-> live\3a__end__;
	live\3allm -.-> live\3atools;
	live\3allm -.-> live\3averify;
	live\3atools --> live\3allm;
	live\3averify --> live\3a__end__;
	end
	subgraph mixed
	mixed\3a__start__(<p>__start__</p>)
	mixed\3allm(llm)
	mixed\3atools(tools)
	mixed\3averify(verify)
	mixed\3a__end__(<p>__end__</p>)
	mixed\3a__start__ --> mixed\3allm;
	mixed\3allm -.-> mixed\3a__end__;
	mixed\3allm -.-> mixed\3atools;
	mixed\3allm -.-> mixed\3averify;
	mixed\3atools --> mixed\3allm;
	mixed\3averify --> mixed\3a__end__;
	end
	classDef default fill:#f2f0ff,line-height:1.2
	classDef first fill-opacity:0
	classDef last fill:#bfb6fc
```
