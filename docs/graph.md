# Grafo del agente

Generado por `clinic-rag graph --mermaid --write docs/graph.md`. No lo edite a mano:
el test de deriva falla si el grafo compilado y este documento difieren.

```mermaid
---
config:
  flowchart:
    curve: linear
---
graph TD;
	__start__(<p>__start__</p>)
	intake(intake)
	guard_input(guard_input)
	respond_policy(respond_policy)
	classify(classify)
	plan_queries(plan_queries)
	retrieve_one(retrieve_one)
	grade(grade)
	requery(requery)
	build_context(build_context)
	generate(generate)
	validate_citations(validate_citations)
	judge_groundedness(judge_groundedness)
	finalize(finalize)
	abstain(abstain)
	__end__(<p>__end__</p>)
	__start__ --> intake;
	classify -.-> abstain;
	classify -.-> plan_queries;
	classify -. &nbsp;policy&nbsp; .-> respond_policy;
	guard_input -. &nbsp;continue&nbsp; .-> classify;
	guard_input -. &nbsp;policy&nbsp; .-> respond_policy;
	intake --> guard_input;
	plan_queries -.-> abstain;
	abstain --> __end__;
	respond_policy --> __end__;
	classDef default fill:#f2f0ff,line-height:1.2
	classDef first fill-opacity:0
	classDef last fill:#bfb6fc
```
