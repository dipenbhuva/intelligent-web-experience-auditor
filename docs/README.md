# Pane documentation

Pane audits a public website and produces a report in which every finding points at the evidence
it rests on. These pages explain how it is built. Start with the architecture page; the rest can
be read in any order.

| Page | What it covers |
|---|---|
| [Architecture](architecture.md) | The whole system on one page: stack, pipeline, data flow, where each piece of code lives |
| [Multi-agent system](multi-agent-system.md) | The six runtime agents, their prompts and rules, grounding, retries, failure handling, model choice; the two dev-time agents |
| [Backend](backend.md) | Fetching, HTML extraction, the 26 checks and scoring, the HTTP API, background jobs, storage, exports, configuration |
| [Frontend](frontend.md) | The single-page UI: files, how it talks to the API, rendering untrusted content safely, design system, accessibility |
| [Google PageSpeed Insights](pagespeed.md) | What is requested, how the response becomes evidence, what happens when it is unavailable |
| [Observability](observability.md) | Logfire tracing, logs, metrics, and where to look for each |
| [Testing and evals](testing-and-evals.md) | Unit and regression tests, the two eval layers, how to run them, current results |
| [Build log](build-log.md) | What the optimizer and QA agents found during the build and what changed because of it |

Sample output from a real run against <https://qualifiedigital.com/>:

- [`sample-report.pdf`](sample-report.pdf): the 21-page PDF the "Download PDF report" button produces
- [`sample-report.md`](sample-report.md): the Markdown export
- [`sample-report.json`](sample-report.json): the full report as stored and served by the API
- [`screenshots/`](screenshots): the UI at each step of that run

## The idea in five lines

1. **Code observes.** Fixed checks and Google PageSpeed record facts about the site. Each fact is an *evidence item* with a stable id.
2. **AI interprets.** Agents explain what matters and what to change, but may only cite evidence ids that exist and quote text that is really on the site.
3. **Code verifies.** An answer that cites a missing id or an invented quote is sent back to the model; if it cannot correct itself, that agent's output is dropped and the audit continues.
4. **The business sets the order.** An agent works out what the site is for (or the user states it), and findings are ranked by harm to that goal.
5. **Nothing is hidden.** The report shows the evidence, the assumed goal, what was not looked at, and what each agent cost.
