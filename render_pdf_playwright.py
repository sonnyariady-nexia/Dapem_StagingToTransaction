import asyncio
import markdown
import os
from playwright.async_api import async_playwright

async def generate_pdf_from_md(md_file_path, pdf_file_path, title):
    with open(md_file_path, 'r', encoding='utf-8') as f:
        md_content = f.read()

    # Convert markdown to html with extensions
    html_body = markdown.markdown(
        md_content,
        extensions=['tables', 'fenced_code', 'codehilite', 'nl2br']
    )

    # HTML template with Mermaid.js & elegant CSS styling for PDF
    full_html = f"""<!DOCTYPE html>
<html lang="id">
<head>
    <meta charset="UTF-8">
    <title>{title}</title>
    <script src="https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.min.js"></script>
    <style>
        @page {{
            size: A4;
            margin: 20mm 15mm 20mm 15mm;
            @bottom-right {{
                content: counter(page) " / " counter(pages);
                font-family: 'Helvetica Neue', Helvetica, Arial, sans-serif;
                font-size: 9pt;
                color: #666;
            }}
        }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
            color: #24292e;
            line-height: 1.6;
            font-size: 11pt;
            padding: 10px 20px;
        }}
        h1 {{
            color: #1a237e;
            font-size: 22pt;
            border-bottom: 2px solid #1a237e;
            padding-bottom: 8px;
            margin-top: 0;
        }}
        h2 {{
            color: #0d47a1;
            font-size: 16pt;
            border-bottom: 1px solid #eaecef;
            padding-bottom: 5px;
            margin-top: 24px;
        }}
        h3 {{
            color: #1565c0;
            font-size: 13pt;
            margin-top: 18px;
        }}
        p, li {{
            font-size: 10.5pt;
            color: #24292e;
        }}
        code {{
            background-color: #f6f8fa;
            color: #d73a49;
            padding: 2px 6px;
            border-radius: 4px;
            font-family: SFMono-Regular, Consolas, "Liberation Mono", Menlo, monospace;
            font-size: 9.5pt;
        }}
        pre {{
            background-color: #f6f8fa;
            border: 1px solid #e1e4e8;
            border-radius: 6px;
            padding: 12px;
            overflow-x: auto;
        }}
        pre code {{
            background: transparent;
            color: #24292e;
            padding: 0;
            font-size: 9pt;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin: 16px 0;
            font-size: 10pt;
        }}
        th, td {{
            border: 1px solid #d1d5da;
            padding: 8px 12px;
            text-align: left;
        }}
        th {{
            background-color: #f1f8ff;
            color: #0366d6;
            font-weight: 600;
        }}
        tr:nth-child(even) {{
            background-color: #f8f9fa;
        }}
        blockquote {{
            margin: 0;
            padding: 0 1em;
            color: #6a737d;
            border-left: 0.25em solid #dfe2e5;
        }}
        .mermaid {{
            display: flex;
            justify-content: center;
            margin: 20px 0;
            background-color: #fafafa;
            padding: 15px;
            border: 1px solid #e1e4e8;
            border-radius: 6px;
        }}
        img {{
            max-width: 100%;
        }}
        hr {{
            height: 0.25em;
            padding: 0;
            margin: 24px 0;
            background-color: #e1e4e8;
            border: 0;
        }}
    </style>
</head>
<body>
    {html_body}

    <script>
        // Convert language-mermaid code blocks into <div class="mermaid">
        document.querySelectorAll('pre code.language-mermaid, pre code.mermaid').forEach(block => {{
            const pre = block.parentElement;
            const div = document.createElement('div');
            div.className = 'mermaid';
            div.textContent = block.textContent;
            pre.replaceWith(div);
        }});

        mermaid.initialize({{
            startOnLoad: true,
            theme: 'default',
            flowchart: {{ useMaxWidth: true, htmlLabels: true }},
            sequence: {{ useMaxWidth: true }}
        }});
    </script>
</body>
</html>
"""

    temp_html_path = md_file_path.replace('.md', '_temp.html')
    with open(temp_html_path, 'w', encoding='utf-8') as f:
        f.write(full_html)

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        
        # Open file in browser
        file_url = f"file:///{os.path.abspath(temp_html_path).replace('\\', '/')}"
        await page.goto(file_url, wait_until="networkidle")
        
        # Wait extra moment for Mermaid to render SVG
        await page.wait_for_timeout(2000)
        
        # Generate PDF
        await page.pdf(
            path=pdf_file_path,
            format="A4",
            print_background=True,
            margin={"top": "20mm", "bottom": "20mm", "left": "15mm", "right": "15mm"}
        )
        
        await browser.close()
        
    if os.path.exists(temp_html_path):
        os.remove(temp_html_path)

    print(f"Successfully generated PDF: {pdf_file_path}")

async def main():
    base_dir = r"c:\Project\MigrasiDataKlaimDapem"
    
    # Generate PDF for MIGRATION_DOCUMENTATION.md
    await generate_pdf_from_md(
        os.path.join(base_dir, "MIGRATION_DOCUMENTATION.md"),
        os.path.join(base_dir, "MIGRATION_DOCUMENTATION.pdf"),
        "Dokumentasi Migrasi Data Klaim Dapem"
    )
    
    # Generate PDF for README.md
    await generate_pdf_from_md(
        os.path.join(base_dir, "README.md"),
        os.path.join(base_dir, "README.pdf"),
        "README - Migrasi Data Klaim Dapem"
    )

if __name__ == "__main__":
    asyncio.run(main())
