# Web audit: https://qualifiedigital.com/

_2026-12-13 22:38 UTC · 3 page(s) · 19 verified finding(s)_

**What this site is for (inferred by AI from the site):** A successful visit leads a prospective client to get in touch with the agency about its services or products, after reading its capabilities and case studies.

- Business: A customer experience agency offering consulting and technology services, plus two software products.
- Audience: Enterprise brands and their marketing and digital teams, with case studies centred on healthcare, and also job candidates.
- Main goal: enquiries

This is a customer experience agency whose site should lead enterprise prospects to get in touch after reading its capabilities and case studies. The weakest point is that pages give readers few clear next steps toward an enquiry: most services and products pages offer only a generic "Contact" link, and service links all use the same vague label. Search visibility and mobile speed also hold it back, with no page descriptions or main headings and slow image-heavy pages on phones; SEO scores 54 on our own HTML checks against 82 on Google's Lighthouse test of the home page. Accessibility scores 26 on our checks but 83 on Lighthouse, and the findings back the lower figure, including a missing page language and an unlabelled logo link, both cheap fixes.

## Scores (automated checks, not AI)

| Dimension | Pane's HTML checks | Pass | Warn | Fail | Lighthouse (first page) | Findings |
|---|---|---|---|---|---|---|
| seo | 54 | 6 | 6 | 9 | 82 | 5, worst high |
| accessibility | 26 | 4 | 5 | 9 | 83 | 5, worst high |
| performance | 70 | 15 | 3 | 6 | 77 | 5, worst high |
| content | n/a | 0 | 0 | 0 | n/a | 4, worst high |

## Fix first

1. **Only one enquiry label, "Contact", found on the services and products pages** (F16): Adding specific enquiry links after services and case studies directly gives prospects the next step the site exists to produce.
2. **Lighthouse estimates 7,161 KiB image savings; LCP is 4.7 s on mobile** (F11): Resizing oversized images cuts the slow mobile load, so prospects reach the capabilities and case studies that lead to an enquiry instead of waiting or leaving.
3. **No meta description on the home, Services or Products pages** (F1): Writing meta descriptions puts the agency's own pitch in search results, bringing more qualified prospects to the site, at low effort.
4. **No <h1> on the home, Services or Products pages** (F2): Adding a main heading to each key page helps search engines match the agency to the services prospects search for, and it is a quick template change.
5. **Home page's main in-body link is "Get to know us", and every service link reads "Read a little more about us"** (F17): Renaming the six identical service links to name each service helps prospects find the capability they need and move toward contact.

## Findings

### F1 · No meta description on the home, Services or Products pages

seo · severity **high** · effort low · observed · confidence 90%

**Observed:** The HTML check found no meta description on /, /services/ or /products/. Lighthouse independently reported 'Document does not have a meta description' for the home page, so the two sources agree.

**Why it matters:** Without a description, search engines build the result snippet from whatever page text they choose. For an agency that needs prospects to click through to its capabilities and get in touch, this leaves the pitch in search results to chance.

**Do this:** Add a unique <meta name="description"> in the <head> of each page, about 120-155 characters. For example, on /services/: <meta name="description" content="Customer experience consulting and technology services for enterprise brands. See our capabilities and healthcare case studies, then talk to our team.">. Write equivalent copy for / and /products/.

**How to check it worked:** Re-run the audit: p1.seo.meta-description, p2.seo.meta-description and p3.seo.meta-description should pass, and psi.seo.meta-description should score 1.

**Evidence:**
- `p1.seo.meta-description` (https://qualifiedigital.com/): No meta description found.
- `p2.seo.meta-description` (https://qualifiedigital.com/services/): No meta description found.
- `p3.seo.meta-description` (https://qualifiedigital.com/products/): No meta description found.
- `psi.seo.meta-description` (https://qualifiedigital.com/): Lighthouse: Document does not have a meta description.

### F2 · No <h1> on the home, Services or Products pages

seo · severity **high** · effort low · observed · confidence 85%

**Observed:** The server HTML of /, /services/ and /products/ contains no <h1> element.

**Why it matters:** The main heading is a clear signal of what each page is about. Without it, search engines have less to go on for the topics a prospective client would search for, such as customer experience services or the two software products.

**Do this:** Add one <h1> per page that states its topic. For example: / -> <h1>Customer experience consulting and technology for enterprise brands</h1>; /services/ -> <h1>Customer experience services</h1>; /products/ -> <h1>Our software products</h1>. If a visual heading already exists, a guess is that it uses a <div> or <h2> and should be changed to <h1>. If it is injected by JavaScript, render it in the server HTML.

**How to check it worked:** Re-run the audit: p1.seo.h1, p2.seo.h1 and p3.seo.h1 should each report exactly one <h1>.

**Evidence:**
- `p1.seo.h1` (https://qualifiedigital.com/): No <h1> on the page.
- `p2.seo.h1` (https://qualifiedigital.com/services/): No <h1> on the page.
- `p3.seo.h1` (https://qualifiedigital.com/products/): No <h1> on the page.

### F3 · Open Graph tags missing on all three pages

seo · severity **medium** · effort low · observed · confidence 90%

**Observed:** og:title, og:description and og:image are all missing on /, /services/ and /products/.

**Why it matters:** When a page is shared in a chat, on LinkedIn or by email, the platform has to guess the preview. A poor or empty preview weakens the first impression for the enterprise buyers and candidates who receive these links.

**Do this:** Add to the <head> of each page, with values specific to that page. For example, on /: <meta property="og:title" content="Qualified Digital | Customer Experience Company"> <meta property="og:description" content="[same text as the meta description]"> <meta property="og:image" content="https://qualifiedigital.com/[1200x630 image path]">. Add og:url and og:type too.

**How to check it worked:** Re-run the audit: p1.seo.open-graph, p2.seo.open-graph and p3.seo.open-graph should pass. Also paste a URL into a link-preview debugger to see the card.

**Evidence:**
- `p1.seo.open-graph` (https://qualifiedigital.com/): Missing Open Graph tags: og:title, og:description, og:image.
- `p2.seo.open-graph` (https://qualifiedigital.com/services/): Missing Open Graph tags: og:title, og:description, og:image.
- `p3.seo.open-graph` (https://qualifiedigital.com/products/): Missing Open Graph tags: og:title, og:description, og:image.

### F4 · No canonical link on any of the three pages

seo · severity **medium** · effort low · observed · confidence 80%

**Observed:** None of /, /services/ or /products/ has a <link rel="canonical">.

**Why it matters:** Without a canonical, URL variants such as tracking parameters, a trailing-slash difference or http/https may be treated as separate pages. This can split ranking signals. The evidence does not show that such duplicates exist, so this is a precaution.

**Do this:** Add a self-referencing canonical in each <head>. For example, on the home page: <link rel="canonical" href="https://qualifiedigital.com/">. On /services/ use href="https://qualifiedigital.com/services/", and on /products/ use href="https://qualifiedigital.com/products/".

**How to check it worked:** Re-run the audit: p1.seo.canonical, p2.seo.canonical and p3.seo.canonical should pass.

**Evidence:**
- `p1.seo.canonical` (https://qualifiedigital.com/): No <link rel="canonical">.
- `p2.seo.canonical` (https://qualifiedigital.com/services/): No <link rel="canonical">.
- `p3.seo.canonical` (https://qualifiedigital.com/products/): No <link rel="canonical">.

### F5 · Images on the home page lack alt attributes, and no structured data is present

seo · severity **medium** · effort medium · observed · confidence 80%

**Observed:** Lighthouse reports that image elements on the home page have no [alt] attribute; the sample shows three <img loading="lazy"> tags. The home page's Lighthouse SEO score is 82/100. The HTML check found no JSON-LD on any of the three pages.

**Why it matters:** Images without alt text give search engines no description of them, which hurts image search and accessibility. With no Organization markup, search engines have less explicit information about who the agency is, which matters for a brand that wants to be found by enterprise buyers and candidates.

**Do this:** Add descriptive alt text to each content image, for example alt="Clinician using a patient portal designed by Qualified Digital", and use alt="" for purely decorative images. Add JSON-LD in the home page <head>: <script type="application/ld+json">{"@context":"https://schema.org","@type":"Organization","name":"Qualified Digital","url":"https://qualifiedigital.com/"}</script>, and add the logo and social profile URLs.

**How to check it worked:** Re-run the audit: psi.seo.image-alt should pass, the Lighthouse SEO score in psi.seo.score should rise, and p1.seo.structured-data should report JSON-LD found.

**Evidence:**
- `psi.seo.image-alt` (https://qualifiedigital.com/): Lighthouse: Image elements do not have `[alt]` attributes.
- `psi.seo.score` (https://qualifiedigital.com/): Lighthouse seo score: 82/100 (Google PageSpeed, mobile lab run).
- `p1.seo.structured-data` (https://qualifiedigital.com/): No JSON-LD structured data in the HTML.
- `p2.seo.structured-data` (https://qualifiedigital.com/services/): No JSON-LD structured data in the HTML.
- `p3.seo.structured-data` (https://qualifiedigital.com/products/): No JSON-LD structured data in the HTML.

### F6 · Header logo link has no accessible name on all three pages checked

accessibility · severity **high** · effort low · observed · confidence 93%

**Observed:** On the home, services and products pages, 1 link has no accessible name: the link with class global-header__logo, which contains only an SVG. Lighthouse also reports 'Links do not have a discernible name' for the same element on the home page.

**Why it matters:** Screen reader users hear an unlabelled link where the way back to the home page should be. For a site whose goal is to get prospective clients to browse capabilities and case studies and then make contact, this weakens orientation and navigation on every page.

**Do this:** In the shared header template, give the logo link a name, e.g. <a class="global-header__logo" href="/" aria-label="Qualifi Digital home"> and add aria-hidden="true" focusable="false" to the <svg>. Alternatively put <title>Qualifi Digital</title> inside the SVG, or add visually hidden text.

**How to check it worked:** Re-run the audit: p1.a11y.control-names, p2.a11y.control-names and p3.a11y.control-names should pass, and psi.a11y.link-name should no longer list the logo link.

**Evidence:**
- `p1.a11y.control-names` (https://qualifiedigital.com/): 1 links or buttons have no accessible name.
- `p2.a11y.control-names` (https://qualifiedigital.com/services/): 1 links or buttons have no accessible name.
- `p3.a11y.control-names` (https://qualifiedigital.com/products/): 1 links or buttons have no accessible name.
- `psi.a11y.link-name` (https://qualifiedigital.com/): Lighthouse: Links do not have a discernible name.

### F7 · <html> element has no lang attribute on all three pages checked

accessibility · severity **high** · effort low · observed · confidence 95%

**Observed:** The home, services and products pages all report that <html> has no lang attribute.

**Why it matters:** Screen readers can't reliably choose the correct pronunciation rules, so content such as case studies and service descriptions may be read aloud poorly. This affects the agency's enterprise and healthcare audience as well as job candidates who use assistive technology. It is a WCAG 3.1.1 (Language of Page) failure.

**Do this:** In the base layout template, change the opening tag to <html lang="en"> (or the correct language or regional variant, such as en-US).

**How to check it worked:** Re-run the audit: p1.a11y.lang, p2.a11y.lang and p3.a11y.lang should report pass.

**Evidence:**
- `p1.a11y.lang` (https://qualifiedigital.com/): <html> has no lang attribute.
- `p2.a11y.lang` (https://qualifiedigital.com/services/): <html> has no lang attribute.
- `p3.a11y.lang` (https://qualifiedigital.com/products/): <html> has no lang attribute.

### F8 · Some images have no alt attribute on all three pages checked

accessibility · severity **medium** · effort medium · observed · confidence 90%

**Observed:** 9 of 67 images on the home page, 3 of 55 on the services page and 3 of 49 on the products page have no alt attribute. Lighthouse also flags images without [alt] on the home page. The services and products snippets show Sanity CDN images with no alt.

**Why it matters:** Without an alt attribute, screen readers may announce file names or skip the image. Where the images carry meaning, such as case study or product visuals, that information is lost. Decorative images should be marked as decorative.

**Do this:** In the Sanity image component, output alt on every <img>. Use descriptive text for meaningful images, such as alt="Care team member using the member app" (adjust to the actual image), and alt="" for decorative ones. Consider making alt a required field in the CMS image schema.

**How to check it worked:** Re-run the audit: missing_alt in p1.a11y.image-alt, p2.a11y.image-alt and p3.a11y.image-alt should be 0, and psi.a11y.image-alt should pass.

**Evidence:**
- `p1.a11y.image-alt` (https://qualifiedigital.com/): 9 of 67 images have no alt attribute.
- `p2.a11y.image-alt` (https://qualifiedigital.com/services/): 3 of 55 images have no alt attribute.
- `p3.a11y.image-alt` (https://qualifiedigital.com/products/): 3 of 49 images have no alt attribute.
- `psi.a11y.image-alt` (https://qualifiedigital.com/): Lighthouse: Image elements do not have `[alt]` attributes.

### F9 · Lighthouse reports insufficient colour contrast and small touch targets on the home page

accessibility · severity **medium** · effort medium · observed · confidence 80%

**Observed:** Lighthouse fails colour contrast for text in <span> elements and fails touch target size or spacing, naming the announcement-banner-close button. The home page accessibility score is 83/100. The evidence does not give the specific colours or ratios.

**Why it matters:** Low-contrast text is hard to read for users with low vision or in bright light. A small close button is hard to hit for people with motor impairments or on touch screens. Both can make the agency's messaging and calls to contact harder to use.

**Do this:** Identify the failing spans in Lighthouse's detailed output and raise text/background contrast to at least 4.5:1 for normal text. Give .announcement-banner-close a hit area of at least 24×24 CSS px, e.g. min-width:24px; min-height:24px; padding:8px, or more spacing from neighbouring targets.

**How to check it worked:** Re-run PageSpeed: psi.a11y.color-contrast and psi.a11y.target-size should pass and psi.a11y.score should rise above 83.

**Evidence:**
- `psi.a11y.color-contrast` (https://qualifiedigital.com/): Lighthouse: Background and foreground colors do not have a sufficient contrast ratio.
- `psi.a11y.target-size` (https://qualifiedigital.com/): Lighthouse: Touch targets do not have sufficient size or spacing.
- `psi.a11y.score` (https://qualifiedigital.com/): Lighthouse accessibility score: 83/100 (Google PageSpeed, mobile lab run).

### F10 · Heading levels skip from h2 to h4 in the 'Featured Work' section on all three pages

accessibility · severity **low** · effort low · observed · confidence 85%

**Observed:** The heading structure skips one level on the home, services and products pages: an h2 'Featured Work' is followed by an h4 case-study card heading. Lighthouse flags <h4 class="card__heading"> on the home page.

**Why it matters:** Screen reader users who navigate by headings get a distorted outline of the page, which makes it harder to scan the case studies that help persuade prospective clients.

**Do this:** Change the card heading from h4 to h3 in the shared case-study card component (class card__heading), and keep CSS sizing independent of the heading level.

**How to check it worked:** Re-run the audit: p1.a11y.heading-order, p2.a11y.heading-order and p3.a11y.heading-order should show 0 skips, and psi.a11y.heading-order should pass.

**Evidence:**
- `p1.a11y.heading-order` (https://qualifiedigital.com/): Heading levels skip 1 time(s).
- `p2.a11y.heading-order` (https://qualifiedigital.com/services/): Heading levels skip 1 time(s).
- `p3.a11y.heading-order` (https://qualifiedigital.com/products/): Heading levels skip 1 time(s).
- `psi.a11y.heading-order` (https://qualifiedigital.com/): Lighthouse: Heading elements are not in a sequentially-descending order.

### F11 · Lighthouse estimates 7,161 KiB image savings; LCP is 4.7 s on mobile

performance · severity **high** · effort medium · observed · confidence 85%

**Observed:** On the home page, Lighthouse (emulated mobile) flags "Improve image delivery" with estimated savings of 7,161 KiB, and reports LCP of 4.7 s, Speed Index of 5.3 s and a performance score of 77/100. The flagged images are served from cdn.sanity.io. No real-user field data exists for this URL, so these are lab numbers only.

**Why it matters:** Prospective enterprise clients and candidates arriving on a phone wait for image-heavy pages before seeing the capabilities and case studies that lead to an enquiry. The page is also heavy for visitors on slower connections.

**Do this:** For the cdn.sanity.io images on the home page, request resized and modern-format versions using Sanity's image URL parameters, e.g. append `?w=800&auto=format&q=75` and use `srcset`/`sizes` (e.g. `srcset="...?w=480&auto=format 480w, ...?w=900&auto=format 900w" sizes="(max-width: 900px) 100vw, 900px"`). Do the same on the /services/ and /products/ templates, which use the same CDN images up to 2000x2000. Also make sure the LCP image is not lazy-loaded and consider `fetchpriority="high"` on it.

**How to check it worked:** Re-run PageSpeed on the home page: psi.perf.image-delivery-insight estimated savings should drop sharply and psi.perf.lcp should fall.

**Evidence:**
- `psi.perf.image-delivery-insight` (https://qualifiedigital.com/): Lighthouse: Improve image delivery (Est savings of 7,161 KiB).
- `psi.perf.lcp` (https://qualifiedigital.com/): Largest Contentful Paint: 4.7 s (Lighthouse lab run, emulated mobile).
- `psi.perf.speed-index` (https://qualifiedigital.com/): Speed Index: 5.3 s (Lighthouse lab run, emulated mobile).
- `psi.perf.score` (https://qualifiedigital.com/): Lighthouse performance score: 77/100 (Google PageSpeed, mobile lab run).

### F12 · 49 of 64 home-page images after the first three lack loading="lazy"

performance · severity **medium** · effort low · observed · confidence 85%

**Observed:** The HTML check found that 49 of 64 images after the first three on the home page do not use loading="lazy". The same pattern appears on /services/ (44 of 52) and /products/ (38 of 46). The home page has 67 images in total.

**Why it matters:** The browser may fetch dozens of large case-study and service images that the visitor has not scrolled to, competing with the content they actually came to read. This slows the pages that lead to an enquiry.

**Do this:** In the shared image component or template, add `loading="lazy"` and `decoding="async"` to every `<img>` after the first few (e.g. `<img loading="lazy" decoding="async" ...>`). Leave the first, most important image eager.

**How to check it worked:** On re-audit, p1.perf.lazy-images, p2.perf.lazy-images and p3.perf.lazy-images should report few or no images after the first three without loading="lazy".

**Evidence:**
- `p1.perf.lazy-images` (https://qualifiedigital.com/): 49 of 64 images after the first three do not use loading="lazy".
- `p2.perf.lazy-images` (https://qualifiedigital.com/services/): 44 of 52 images after the first three do not use loading="lazy".
- `p3.perf.lazy-images` (https://qualifiedigital.com/products/): 38 of 46 images after the first three do not use loading="lazy".

### F13 · Render-blocking CSS requests flagged by Lighthouse (est. 1,510 ms savings)

performance · severity **medium** · effort medium · observed · confidence 70%

**Observed:** Lighthouse lists render-blocking requests on the home page with estimated savings of 1,510 ms, including use.typekit.net/kah1zkz.css, /_astro/Layout.SFXIwop0.css and p.typekit.net/p.css. First Contentful Paint is 2.3 s. The HTML check separately finds one synchronous external script in the <head>, https://consent.cookiebot.com/uc.js, on all three pages checked.

**Why it matters:** Visitors see a blank page for longer on first load, which delays the first view of the agency's message on every page checked.

**Do this:** Inline the critical CSS from Layout.SFXIwop0.css (Astro's `inlineStylesheets: 'auto'` option can help), load the Typekit CSS with `<link rel="preload" as="style" onload="this.rel='stylesheet'">` or switch to self-hosted fonts, and keep the Cookiebot script in the <head> but note that Cookiebot's own guidance generally requires it to load early. Test any change to its loading so consent still works.

**How to check it worked:** Re-run PageSpeed: psi.perf.render-blocking-insight savings should shrink and psi.perf.fcp should fall below 2.3 s.

**Evidence:**
- `psi.perf.render-blocking-insight` (https://qualifiedigital.com/): Lighthouse: Render-blocking requests (Est savings of 1,510 ms).
- `psi.perf.fcp` (https://qualifiedigital.com/): First Contentful Paint: 2.3 s (Lighthouse lab run, emulated mobile).
- `p1.perf.blocking-scripts` (https://qualifiedigital.com/): 1 external scripts in <head> load without async or defer.

### F14 · All images on the three pages checked lack width/height attributes

performance · severity **low** · effort low · observed · confidence 70%

**Observed:** 67 of 67 images on the home page, 55 of 55 on /services/ and 49 of 49 on /products/ have no width/height. Lighthouse nonetheless measured a CLS of 0 on the home page.

**Why it matters:** Since the measured home-page CLS is 0, there is no demonstrated shift today. Missing dimensions remain a risk if layout or CSS changes, and the other two pages were not measured by Lighthouse.

**Do this:** Output intrinsic dimensions in the image component. The Sanity filenames already contain them (e.g. 900x600), so render `<img width="900" height="600" ...>` or use CSS `aspect-ratio`.

**How to check it worked:** On re-audit, p1.perf.image-dimensions, p2.perf.image-dimensions and p3.perf.image-dimensions should report 0 images without dimensions; psi.perf.cls should stay at 0.

**Evidence:**
- `p1.perf.image-dimensions` (https://qualifiedigital.com/): 67 of 67 images lack width/height, which can cause layout shift while they load.
- `p2.perf.image-dimensions` (https://qualifiedigital.com/services/): 55 of 55 images lack width/height, which can cause layout shift while they load.
- `p3.perf.image-dimensions` (https://qualifiedigital.com/products/): 49 of 49 images lack width/height, which can cause layout shift while they load.
- `psi.perf.cls` (https://qualifiedigital.com/): Cumulative Layout Shift: 0 (Lighthouse lab run, emulated mobile).

### F15 · Third-party consent and font resources have inefficient cache lifetimes and font-display

performance · severity **low** · effort low · observed · confidence 60%

**Observed:** Lighthouse flags short cache lifetimes (est. 36 KiB savings) for Cookiebot and Typekit resources, and flags Typekit font files for font display (est. 30 ms savings).

**Why it matters:** The effect is small and mostly on third-party files the agency does not control, so it is a minor part of load time.

**Do this:** Add `font-display: swap` via the Typekit project settings (or self-host the fonts and set long `Cache-Control: max-age=31536000, immutable`). Leave Cookiebot's cache headers as they are, since they are set by the vendor.

**How to check it worked:** Re-run PageSpeed: psi.perf.font-display-insight should pass and the cache insight should list fewer resources.

**Evidence:**
- `psi.perf.cache-insight` (https://qualifiedigital.com/): Lighthouse: Use efficient cache lifetimes (Est savings of 36 KiB).
- `psi.perf.font-display-insight` (https://qualifiedigital.com/): Lighthouse: Font display (Est savings of 30 ms).

### F16 · Only one enquiry label, "Contact", found on the services and products pages

content · severity **high** · effort low · observed · confidence 70%

**Observed:** The crawler found 2 distinct call-to-action labels on the home page ("Contact", "Get to know us") and only "Contact" on the services and products pages. The services page text moves from capabilities to products to case studies and offers no sentence inviting the reader to discuss a project. The closing line on the home and products pages is "We are out to connect great brands with healthy solutions... and you're invited." followed by the label "Connect".

**Why it matters:** The goal is for prospective enterprise clients to enquire after reading capabilities and case studies. A visitor who finishes a service description or case study gets no specific next step. The generic "Contact" and "Connect" labels do not say what happens next or what the agency offers to discuss.

**Do this:** Add a closing block on /services/ and under each service on the home page with a specific enquiry link, e.g. "Talk to us about CX Strategy" linking to the contact form. Rename the footer "Connect" to "Start a conversation" and add a sentence such as "Tell us what you're trying to achieve and we'll reply within [your response time]." Put a "Discuss a project like this" link after each "Read the Case Study" link.

**How to check it worked:** On a re-audit, p1.content.calls-to-action and p2.content.calls-to-action should list service-specific enquiry labels beyond "Contact".

**Evidence:**
- `p1.content.calls-to-action` (https://qualifiedigital.com/): 2 distinct call-to-action labels.
- `p2.content.calls-to-action` (https://qualifiedigital.com/services/): 1 distinct call-to-action labels.
- `p3.content.calls-to-action` (https://qualifiedigital.com/products/): 1 distinct call-to-action labels.
- `p2.content.page-text` (https://qualifiedigital.com/services/): First 6000 characters of visible text, in source order.

### F17 · Home page's main in-body link is "Get to know us", and every service link reads "Read a little more about us"

content · severity **medium** · effort low · observed · confidence 65%

**Observed:** After the opening statement the home page's link is "Get to know us". Each of the six service blocks ends with the identical link text "Read a little more about us", though the blocks describe different services (CX Strategy, Data & AI, Technology and others).

**Why it matters:** A prospective client assessing a particular capability sees six identical, vague labels that talk about the agency rather than the service. The labels don't say where each link goes, which makes it harder to pick the service they need and move toward an enquiry.

**Do this:** On the home page, replace each "Read a little more about us" with a label naming its service, such as "Explore CX Strategy" or "Explore Data & AI". Change "Get to know us" to something like "See what we do" if it leads to services, or keep it only if it leads to an About page.

**How to check it worked:** p1.content.page-text should show distinct link labels per service block instead of six repeats of "Read a little more about us".

**Evidence:**
- `p1.content.page-text` (https://qualifiedigital.com/): All 5154 characters of visible text, in source order.
- `p1.content.calls-to-action` (https://qualifiedigital.com/): 2 distinct call-to-action labels.

### F18 · Products page describes XpConnect® and XpGenerator® in one sentence each, with no audience or proof

content · severity **medium** · effort medium · observed · confidence 60%

**Observed:** The products page has 295 words. Each product has one sentence and an "Explore" link. The XpConnect® sentence does not say which platforms or what kind of content. The XpGenerator® sentence mentions Adobe content and compliant PDFs but not the audience, such as life sciences teams. The page offers only "Contact" as an enquiry label.

**Why it matters:** Two software products are part of what the agency sells. A marketing or digital lead cannot tell from this page whether either product fits their problem, and there is no demo or enquiry link beside either product.

**Do this:** Under each product add 2–3 sentences covering who it is for, the problem it solves and the systems it works with. Add a product-specific enquiry link such as "Request an XpGenerator® demo". Change "Explore XPConnect" to "Explore XpConnect®" to match the product name.

**How to check it worked:** p3.content.page-text should show longer product descriptions and a product-specific enquiry link, and p3.content.calls-to-action should list more than "Contact".

**Evidence:**
- `p3.content.page-text` (https://qualifiedigital.com/products/): All 1899 characters of visible text, in source order.
- `p3.content.word-count` (https://qualifiedigital.com/products/): 295 words of visible text.

### F19 · Service copy is abstract; case study teasers carry little outcome detail

content · severity **medium** · effort medium · observed · confidence 50%

**Observed:** The home page's first heading is "Connection isn’t what we make, it’s how we work." Service blocks use lines such as "Turn intelligence into action." and "Make every moment more connected." The case study teasers are one line each, for example "Making healthcare onboarding clearer from day one." Only one has a figure ("1,000+ locations"). The home page does say "a customer experience company connecting strategy, creative, data, AI, and technology".

**Why it matters:** The audience is enterprise marketing and digital teams, with healthcare case studies. The slogans don't tell them what problems the agency solves, so they have to open each case study to find evidence. Healthcare is the case-study focus, but the home page's service copy does not mention it.

**Do this:** Beside each case study link, add a one-line result in the form "[client type]: [what changed]". Add a sentence on the home page naming the sectors served, e.g. "We work with enterprise brands, particularly in healthcare and life sciences." Keep the slogans as headings and put a plain-language line under each.

**How to check it worked:** p1.content.page-text should show the sectors named near the opening statement and a result line beside each case study teaser.

**Evidence:**
- `p1.content.page-text` (https://qualifiedigital.com/): All 5154 characters of visible text, in source order.
- `p2.content.page-text` (https://qualifiedigital.com/services/): First 6000 characters of visible text, in source order.

## Limitations

- 3 page(s) were audited; the rest of the site was not visited.
- What the business is and what its site is for was inferred by AI from the pages, not confirmed by anyone. Priorities rest on that reading; state the goal in the form to set it yourself.
- Checks with ids starting p1, p2… read the HTML and headers the server returns, without running JavaScript. Rendered behaviour (Core Web Vitals, colour contrast) comes only from Google PageSpeed Insights, which measured the first page once on an emulated mid-range phone; other pages were not measured that way, and lab numbers vary from run to run.
- The response time under Evidence is one request from the machine running this tool.
- Scores are a weighted pass rate of the automated checks listed under Evidence. They are not produced by the AI and are not comparable to Lighthouse scores.
