# Company Blog & AEO Publishing via WPVibe (Stage 4)

Use the **WPVibe MCP** connector so the YouTube video and the company WordPress blog post reinforce each other as a single authoritative SEO/AEO entity.

---

## Step 1 — Discover Site & Check Whether Blog Post Exists

1. Call WPVibe `list_sites` to get the active WordPress site identifier.
2. Search existing posts via WPVibe `rest_api` (e.g., `GET /wp/v2/posts?search=<core topic>&per_page=20`) or check the target slug directly (`GET /wp/v2/posts?slug=<slug>`).

---

## Step 2A — If Blog Post Is Missing (Create New Post via WPVibe)

When no matching blog article exists on the company site:
1. Draft a complete, publication-grade SEO/AEO article grounded strictly in the cleaned video transcript (`work/youtube_clean.srt`) and Stage 3 keyword research:
   - Clean H1 matching target search intent (**never include client names in URLs or titles** if company brand policy restricts it)
   - Direct answer / TL;DR summary near the top (for AI search / AEO extraction)
   - Responsive `16:9` YouTube embed placed prominently near the top (below intro/TL;DR)
   - Structured H2/H3 sections mirroring the video's chapters, tables/checklists, and a clear CTA to the relevant company service page
   - `VideoObject` JSON-LD schema block (see template below)
2. Present a concise approval summary to the user (slug, title, meta description, outline, schema) before publishing live.
3. Create the post via WPVibe (draft first if requested, or publish live upon user approval).
4. Record the live `blog_url` and immediately verify the original YouTube video description links to this exact `blog_url`.

---

## Step 2B — If Blog Post Already Exists (Embed Video + VideoObject Schema)

1. Back up the existing post content locally before editing (`rest_api` `GET /wp/v2/posts/<id>?context=edit`).
2. Present a numbered approval list of exact changes (embed location, responsive wrapper CSS, `VideoObject` JSON-LD block) before applying live edits.
3. Apply atomic edit via WPVibe content edit / `rest_api` `POST /wp/v2/posts/<id>`:
   - Insert responsive `16:9` YouTube iframe wrapper (`?rel=0`):
     ```html
     <div class="vge-video-embed" style="position:relative;width:100%;aspect-ratio:16/9;margin:2rem 0;border-radius:12px;overflow:hidden;background:#000;">
       <iframe
         src="https://www.youtube.com/embed/VIDEO_ID?rel=0"
         title="EXACT_VIDEO_TITLE"
         style="position:absolute;inset:0;width:100%;height:100%;border:0;"
         loading="lazy"
         allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
         referrerpolicy="strict-origin-when-cross-origin"
         allowfullscreen>
       </iframe>
     </div>
     ```
   - Inject `VideoObject` JSON-LD schema with `Clip` chapters:
     ```html
     <script type="application/ld+json">
     {
       "@context": "https://schema.org",
       "@type": "VideoObject",
       "name": "EXACT_VIDEO_TITLE",
       "description": "CONCISE_SEO_DESCRIPTION",
       "thumbnailUrl": [
         "https://i.ytimg.com/vi/VIDEO_ID/maxresdefault.jpg"
       ],
       "uploadDate": "YYYY-MM-DD",
       "duration": "PT6M37S",
       "embedUrl": "https://www.youtube.com/embed/VIDEO_ID",
       "contentUrl": "https://www.youtube.com/watch?v=VIDEO_ID",
       "publisher": {
         "@type": "Organization",
         "name": "COMPANY_NAME",
         "url": "https://example.com/"
       },
       "hasPart": [
         {
           "@type": "Clip",
           "name": "Chapter 1 Name",
           "startOffset": 0,
           "endOffset": 75,
           "url": "https://www.youtube.com/watch?v=VIDEO_ID&t=0s"
         }
       ]
     }
     </script>
     ```

---

## Step 3 — Cache Flush & Live Visual QA

1. Flush WordPress caches via WPVibe (`run_wp_cli` or cache plugin clear):
   - Page cache (e.g., WP Super Cache / Cloudflare / Nginx cache)
   - SEO sitemap cache (e.g., Rank Math / Yoast)
   - Object cache
2. Verify via browser visual QA on the live public URL:
   - Exact `16:9` aspect ratio on **desktop** (zero black pillarboxes, zero horizontal overflow, zero displaced adjacent text)
   - Exact `16:9` aspect ratio on **mobile viewport** (`375px` width)
   - Valid `VideoObject` JSON-LD present in rendered HTML (`JSON.parse` passes with zero syntax errors)
   - No unintended regressions on header, footer, or surrounding content blocks.
