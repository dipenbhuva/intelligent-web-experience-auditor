# Evidence review: https://qualifiedigital.com/

For each finding: does the cited evidence support the title and observation? Write your own grade on the `Human grade` line (supported / partly supported / unsupported). The model grade is a first opinion only.

## F16 · Enquiry prompts are a bare "Contact" label and a bare "Connect" button

**Observed (the claim):** The only enquiry-related label found on the services and products pages is "Contact". The homepage adds "Get to know us". In the page text, the closing line "We are out to connect great brands with healthy solutions... and you're invited." is followed only by the word "Connect". None of these labels says what happens next or what to bring.

**Cited evidence:**
- `p1.content.calls-to-action` [info] https://qualifiedigital.com/: 2 distinct call-to-action labels.
- `p2.content.calls-to-action` [info] https://qualifiedigital.com/services/: 1 distinct call-to-action labels.
- `p3.content.calls-to-action` [info] https://qualifiedigital.com/products/: 1 distinct call-to-action labels.
- `p1.content.page-text` [info] https://qualifiedigital.com/: All 5154 characters of visible text, in source order.

**Model grade:** partly_supported · page ok · measurement WRONG · causal claim: none
**Model's objection:** “a bare "Connect" button” goes beyond the evidence. The homepage text shows “Connect” immediately after the invitation, but it does not identify the word as a button. The homepage call-to-action check lists only “Contact” and “Get to know us”.

**Human grade:** 

**Recommendation:** Replace the closing "Connect" button text with an outcome-focused label such as "Talk to our team about your project". Add one line of expectation beside it, for example "Tell us about your content or CX challenge and we'll reply within [your response time]". Use the same wording in the header "Contact" link on the services and products pages, or add a matching button after the services and products sections.

**How to check it worked:** Re-check p1.content.calls-to-action, p2.content.calls-to-action and p3.content.calls-to-action: each should list a descriptive enquiry label in addition to "Contact".

**Model on actionability:** where yes · what yes · verify yes

## F1 · No meta description on the home, services or products pages

**Observed (the claim):** Our HTML check found no meta description on /, /services/ or /products/. Lighthouse independently reports 'Document does not have a meta description' for the home page.

**Cited evidence:**
- `p1.seo.meta-description` [fail] https://qualifiedigital.com/: No meta description found.
- `p2.seo.meta-description` [fail] https://qualifiedigital.com/services/: No meta description found.
- `p3.seo.meta-description` [fail] https://qualifiedigital.com/products/: No meta description found.
- `psi.seo.meta-description` [fail] https://qualifiedigital.com/: Lighthouse: Document does not have a meta description.

**Model grade:** supported · page ok · measurement ok · causal claim: none

**Human grade:** 

**Recommendation:** Add a unique <meta name="description"> in the <head> of each page, about 120-155 characters. For example, on /services/: <meta name="description" content="Customer experience consulting and design for enterprise brands, with experience in healthcare and life sciences. Talk to our team.">. Write equivalent ones for / and /products/.

**How to check it worked:** Re-run the audit: p1.seo.meta-description, p2.seo.meta-description and p3.seo.meta-description should pass, and psi.seo.meta-description should pass.

**Model on actionability:** where yes · what yes · verify yes

## F15 · Six service blocks on the homepage all use the link label "Read a little more about us"

**Observed (the claim):** Each of the six service blocks on the homepage (CX Strategy, Creative, Brand & Design, Data & AI, Technology, Marketing Automation, Work Management) ends with the same text "Read a little more about us". The calls-to-action check finds only two distinct labels on the page: "Contact" and "Get to know us".

**Cited evidence:**
- `p1.content.page-text` [info] https://qualifiedigital.com/: All 5154 characters of visible text, in source order.
- `p1.content.calls-to-action` [info] https://qualifiedigital.com/: 2 distinct call-to-action labels.

**Model grade:** partly_supported · page ok · measurement ok · causal claim: none
**Model's objection:** The title’s “link label” goes beyond the evidence. The visible text confirms that all six service blocks end with “Read a little more about us”, but neither check establishes that the phrase is a link.

**Human grade:** 

**Recommendation:** On https://qualifiedigital.com/, change each link's text to name its service, for example "Explore CX Strategy", "Explore Data & AI" and "Explore Marketing Automation". Where the destination allows, add a second line such as "Talk to us about Data & AI" that goes to the contact page.

**How to check it worked:** On a re-audit, p1.content.calls-to-action should list distinct, service-specific labels instead of one repeated phrase, and p1.content.page-text should no longer repeat "Read a little more about us".

**Model on actionability:** where yes · what yes · verify yes

## F11 · Lighthouse estimates 7,161 KiB image savings; LCP is 4.6 s on mobile home page

**Observed (the claim):** On the home page, Lighthouse's emulated-mobile run reports an LCP of 4.6 s (fail) and a performance score of 78/100. Its 'Improve image delivery' insight estimates 7,161 KiB of savings, with the cited images served from cdn.sanity.io. Our HTML check also found that 49 of 64 images after the first three lack loading="lazy". The source filenames show sizes such as 900x600, 1000x900 and 1000x1000. Google has no real-user data for the URL, so these are lab figures only.

**Cited evidence:**
- `psi.perf.image-delivery-insight` [fail] https://qualifiedigital.com/: Lighthouse: Improve image delivery (Est savings of 7,161 KiB).
- `psi.perf.lcp` [fail] https://qualifiedigital.com/: Largest Contentful Paint: 4.6 s (Lighthouse lab run, emulated mobile).
- `psi.perf.score` [warn] https://qualifiedigital.com/: Lighthouse performance score: 78/100 (Google PageSpeed, mobile lab run).
- `p1.perf.lazy-images` [fail] https://qualifiedigital.com/: 49 of 64 images after the first three do not use loading="lazy".

**Model grade:** partly_supported · page ok · measurement WRONG · causal claim: none
**Model's objection:** “Google has no real-user data for the URL” is not established. The evidence identifies the Lighthouse results as lab measurements but does not report whether Google has real-user data for this URL.

**Human grade:** 

## F17 · Case study blocks share identical "Read the Case Study" links and give no named client or result

**Observed (the claim):** The six Featured Work items each end with the link text "Read the Case Study". Their descriptions are one-line summaries such as "Making healthcare onboarding clearer from day one." and "Streamlining MLR workflows across enterprise content systems." The visible text names no client and states no outcome apart from "1,000+ locations" and "measurable engagement".

**Cited evidence:**
- `p1.content.page-text` [info] https://qualifiedigital.com/: All 5154 characters of visible text, in source order.
- `p1.content.outline` [info] https://qualifiedigital.com/: Heading outline (19 headings).

**Model grade:** partly_supported · page ok · measurement WRONG · causal claim: none
**Model's objection:** “No named client or result” and “states no outcome apart from ‘1,000+ locations’ and ‘measurable engagement’” overstate the evidence. The summaries describe qualitative outcomes, including “Making complex products easier to search, navigate, and discover.” The six repeated labels are visible, but the text and heading outline do not verify that they are links or that the summaries render on one line.

**Human grade:** 

