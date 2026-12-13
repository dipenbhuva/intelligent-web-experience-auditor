# Evidence review: https://qualifiedigital.com/

For each finding: does the cited evidence support the title and observation? Write your own grade on the `Human grade` line (supported / partly supported / unsupported). The model grade is a first opinion only.

## F16 · Homepage hero is abstract and its primary button is not an enquiry action

**Observed (the claim):** The hero describes the company as 'connecting strategy, creative, data, AI, and technology to make experiences feel connected', followed by 'Connection isn’t what we make, it’s how we work.' The only calls to action detected are 'Contact' (in the nav) and 'Get to know us'. The hero offers no enquiry-oriented button and does not say who the work is for or what outcome clients get.

**Cited evidence:**
- `p1.content.opening-text` [info] https://qualifiedigital.com/: First 1500 characters of visible text.
- `p1.content.calls-to-action` [info] https://qualifiedigital.com/: 2 distinct call-to-action labels.

**Model grade:** partly_supported · page ok · measurement ok · causal claim: none
**Model's objection:** “Its primary button” and “The hero offers no enquiry-oriented button” go beyond the evidence. The text order suggests that ‘Contact’ is in the navigation and ‘Get to know us’ follows the hero copy, but the checks do not establish button placement or prominence. “Does not say ... what outcome clients get” is also too absolute: the copy describes experiences that ‘feel connected’ and ‘feel effortless,’ though it names no concrete business result.

**Human grade:** 

**Recommendation:** On the homepage hero, replace or supplement the 'Get to know us' button with a concrete enquiry CTA such as 'Talk to our team' linking to the Contact page. Add one plain sentence naming the audience and outcome, for example the kinds of enterprise brands served and the problems solved (e.g. Adobe-based content, compliance and CX work for healthcare and life sciences).

**How to check it worked:** On re-audit, p1.content.calls-to-action should list an enquiry-oriented label besides 'Contact', and p1.content.opening-text should show a hero sentence that names the audience.

**Model on actionability:** where yes · what yes · verify yes

## F17 · Service sections and case studies end in 'Read' links, with no enquiry prompt

**Observed (the claim):** Each of the six homepage service blocks ends with the link 'Read a little more about us', and each case study with 'Read the Case Study'. The only call-to-action label found on the Services and Products pages is 'Contact'. The homepage's closing line, 'We are out to connect great brands with healthy solutions... and you're invited.', is followed only by 'Connect'.

**Cited evidence:**
- `p1.content.calls-to-action` [info] https://qualifiedigital.com/: 2 distinct call-to-action labels.
- `p2.content.calls-to-action` [info] https://qualifiedigital.com/services/: 1 distinct call-to-action labels.
- `p3.content.calls-to-action` [info] https://qualifiedigital.com/products/: 1 distinct call-to-action labels.

**Model grade:** unsupported · page ok · measurement WRONG · causal claim: none
**Model's objection:** The homepage evidence lists only 'Contact' and 'Get to know us'. It does not establish 'six homepage service blocks', that each ends with 'Read a little more about us' or each case study with 'Read the Case Study', or that those sections have 'no enquiry prompt'. It also does not show the quoted closing line or that it is 'followed only by Connect'. Only the claim that 'Contact' was the sole CTA label found on Services and Products is supported.

**Human grade:** 

**Recommendation:** Rename the per-service links to name the service (e.g. 'Explore CX Strategy') and send them to the relevant section of /services/. After the case study grid and at the foot of /services/ and /products/, add a CTA block such as 'Discuss a project like this' linking to the Contact page. Replace the closing 'Connect' button label with 'Contact us' or 'Start a conversation'.

**How to check it worked:** On re-audit, p2.content.calls-to-action and p3.content.calls-to-action should list more than the single 'Contact' label, and p1.content.calls-to-action should show descriptive service links instead of 'Read a little more about us'.

**Model on actionability:** where yes · what yes · verify yes

## F1 · No meta description on any sampled page

**Observed (the claim):** The homepage, /services/ and /products/ have no meta description in the server HTML. Lighthouse also reports 'Document does not have a meta description' for the homepage, so both checks agree.

**Cited evidence:**
- `p1.seo.meta-description` [fail] https://qualifiedigital.com/: No meta description found.
- `p2.seo.meta-description` [fail] https://qualifiedigital.com/services/: No meta description found.
- `p3.seo.meta-description` [fail] https://qualifiedigital.com/products/: No meta description found.
- `psi.seo.meta-description` [fail] https://qualifiedigital.com/: Lighthouse: Document does not have a meta description.

**Model grade:** supported · page ok · measurement ok · causal claim: none

**Human grade:** 

**Recommendation:** Add a unique <meta name="description"> in the <head> of the homepage, /services/ and /products/, and on the case study and contact pages. Write each as a short summary of what the page offers, with a pointer to getting in touch.

**How to check it worked:** Re-run the audit: p1.seo.meta-description, p2.seo.meta-description and p3.seo.meta-description should pass, and psi.seo.meta-description should score 1.

**Model on actionability:** where yes · what NO · verify yes · What: The recommendation names the meta tag but gives no content attribute value or example description. It only describes what each summary should cover.

## F12 · Almost all below-the-fold images load eagerly on every page checked

**Observed (the claim):** 49 of 64 candidate images on the home page lack loading="lazy", as do 44 of 52 on /services/ and 38 of 46 on /products/.

**Cited evidence:**
- `p1.perf.lazy-images` [fail] https://qualifiedigital.com/: 49 of 64 images after the first three do not use loading="lazy".
- `p2.perf.lazy-images` [fail] https://qualifiedigital.com/services/: 44 of 52 images after the first three do not use loading="lazy".
- `p3.perf.lazy-images` [fail] https://qualifiedigital.com/products/: 38 of 46 images after the first three do not use loading="lazy".

**Model grade:** partly_supported · page ok · measurement ok · causal claim: none
**Model's objection:** “Almost all below-the-fold images load eagerly” overstates the evidence. The counts match, but the checks selected images after the first three, not by viewport position. They recorded missing loading="lazy", not actual loading behavior. The shares range from 77% to 85%, supporting “most” rather than “almost all” on every page.

**Human grade:** 

## F7 · <html> element has no lang attribute on all pages

**Observed (the claim):** The <html> element has no lang attribute on the home, services and products pages. This is likely set in the shared base layout.

**Cited evidence:**
- `p1.a11y.lang` [fail] https://qualifiedigital.com/: <html> has no lang attribute.
- `p2.a11y.lang` [fail] https://qualifiedigital.com/services/: <html> has no lang attribute.
- `p3.a11y.lang` [fail] https://qualifiedigital.com/products/: <html> has no lang attribute.

**Model grade:** partly_supported · page ok · measurement ok · causal claim: unsupported
**Model's objection:** “This is likely set in the shared base layout.” The checks confirm the missing lang attribute on all three named pages but do not show whether they share a base layout or whether it caused the omission.

**Human grade:** 

