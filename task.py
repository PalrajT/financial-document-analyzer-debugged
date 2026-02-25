# -*- coding: utf-8 -*-
## Importing libraries and files
from crewai import Task

from agents import financial_analyst, verifier
from tools import search_tool, FinancialDocumentTool

# ─────────────────────────────────────────────────────────────────────────────
# PROMPT-FIX (analyze_financial_document):
#   Original description told the agent to "maybe solve" the query or "use
#   imagination", include random URLs, and contradict itself in the output.
#   Fixed: clear, structured instructions grounded in document evidence.
#   Also added {file_path} interpolation so the agent knows which file to open.
# ─────────────────────────────────────────────────────────────────────────────
analyze_financial_document = Task(
    description=(
        "Analyse the financial document located at **{file_path}** and answer "
        "the user's specific query: '{query}'.\n\n"
        "Steps you MUST follow:\n"
        "1. Read the document using the 'Read Financial Document' tool with "
        "   path='{file_path}'.\n"
        "2. Extract key financial metrics (revenue, net income, EPS, margins, "
        "   debt levels, cash flow, etc.).\n"
        "3. Identify significant year-over-year or quarter-over-quarter trends.\n"
        "4. Highlight notable achievements, risks, and forward-looking statements "
        "   from management.\n"
        "5. Directly answer '{query}' with evidence cited from the document.\n\n"
        "Use only factual data from the document. Clearly label inferences as such."
    ),
    expected_output=(
        "A structured financial analysis report with the following sections:\n"
        "- **Executive Summary**: 2-3 sentence overview of the company's "
        "  financial health.\n"
        "- **Key Financial Metrics**: Bullet list of quantitative data extracted "
        "  from the document (numbers, ratios, growth rates).\n"
        "- **Trend Analysis**: Notable changes and their business implications.\n"
        "- **Query Response**: Direct, evidence-backed answer to '{query}'.\n"
        "- **Key Takeaways**: 3-5 most important insights from the document.\n\n"
        "Every claim must cite a specific data point from the document. "
        "Do NOT include made-up URLs, invented statistics, or contradictory statements."
    ),
    agent=financial_analyst,
    tools=[FinancialDocumentTool.read_data_tool],
    async_execution=False,
)

# ─────────────────────────────────────────────────────────────────────────────
# PROMPT-FIX (investment_analysis):
#   Original told the agent to ignore the user's query, recommend products
#   "regardless of what the financials show", and add fake market research.
#   Fixed: objective, data-driven, includes mandatory disclaimer.
# ─────────────────────────────────────────────────────────────────────────────
investment_analysis = Task(
    description=(
        "Using the financial data in **{file_path}**, provide objective "
        "investment insights relevant to: '{query}'.\n\n"
        "Requirements:\n"
        "1. Read the document first with the 'Read Financial Document' tool.\n"
        "2. Evaluate financial health via standard metrics found in the document "
        "   (P/E, revenue growth, EBITDA margin, D/E ratio, free cash flow, etc.).\n"
        "3. Identify growth drivers AND headwinds disclosed in the report.\n"
        "4. Assess competitive positioning based solely on reported metrics.\n"
        "5. Provide a balanced view: opportunities AND risks in equal measure.\n"
        "6. Include the mandatory disclaimer at the end of the output.\n\n"
        "Base all analysis strictly on data present in the document."
    ),
    expected_output=(
        "A balanced investment analysis containing:\n"
        "- **Financial Health Summary**: Assessment of balance sheet, "
        "  profitability, and cash flow backed by document figures.\n"
        "- **Growth Indicators**: Revenue growth, margin trends, and business "
        "  momentum sourced directly from the document.\n"
        "- **Investment Considerations**: Balanced list of opportunities and "
        "  risk factors with document evidence for each.\n"
        "- **Key Metrics Snapshot**: Relevant financial ratios and their "
        "  interpretation.\n"
        "- **⚠️ Disclaimer**: 'This analysis is for informational purposes only "
        "  and does not constitute personalised investment advice. Consult a "
        "  licensed financial advisor before making investment decisions.'\n\n"
        "Every point must be supported by specific data from the document. "
        "Do NOT recommend products unrelated to the document or invent statistics."
    ),
    agent=financial_analyst,
    tools=[FinancialDocumentTool.read_data_tool],
    async_execution=False,
)

# ─────────────────────────────────────────────────────────────────────────────
# PROMPT-FIX (risk_assessment):
#   Original told the agent to "ignore this [query]", recommend dangerous
#   strategies for everyone, and invent fake risk models.
#   Fixed: systematic, category-based risk analysis grounded in document data.
# ─────────────────────────────────────────────────────────────────────────────
risk_assessment = Task(
    description=(
        "Conduct a systematic risk assessment of the entity described in "
        "**{file_path}**, contextualised by the user query: '{query}'.\n\n"
        "Assessment steps:\n"
        "1. Read the document using the 'Read Financial Document' tool.\n"
        "2. Identify specific risk factors mentioned or implied by the financial "
        "   data (revenue concentration, leverage, liquidity, macro exposure, etc.).\n"
        "3. Categorise each risk: market, credit, liquidity, operational, "
        "   or regulatory.\n"
        "4. Rate severity (Low / Medium / High) using document evidence.\n"
        "5. Review existing risk mitigation measures the company has disclosed.\n"
        "6. Recommend proportional, practical risk management actions.\n\n"
        "Only assess risks supported by evidence in the document."
    ),
    expected_output=(
        "A structured risk assessment report with:\n"
        "- **Risk Overview**: Overall risk profile derived from financial "
        "  health indicators in the document.\n"
        "- **Risk Register**: Categorised list of identified risks with "
        "  supporting evidence from the document.\n"
        "- **Severity Ratings**: Low / Medium / High rating for each risk "
        "  with a one-sentence justification citing document data.\n"
        "- **Mitigation Strategies**: Practical, proportional recommendations "
        "  for each high- and medium-severity risk.\n"
        "- **Monitoring Indicators**: Key metrics to watch as early-warning "
        "  signals (e.g., 'flag if current ratio drops below 1.0').\n\n"
        "Ratings must be justified by specific data. Do NOT invent risk models, "
        "fabricate research, or recommend dangerous speculative strategies."
    ),
    agent=financial_analyst,
    tools=[FinancialDocumentTool.read_data_tool],
    async_execution=False,
)

# ─────────────────────────────────────────────────────────────────────────────
# PROMPT-FIX (verification):
#   Original said "just guess" and "say it's probably a financial document
#   even if it's not".  Fixed: genuine validation with structured output.
# ─────────────────────────────────────────────────────────────────────────────
verification = Task(
    description=(
        "Verify that the file at **{file_path}** is a valid financial document "
        "and assess its quality.\n\n"
        "Verification checklist:\n"
        "1. Read the file with the 'Read Financial Document' tool.\n"
        "2. Determine the document type (annual report, 10-K, 10-Q, earnings "
        "   release, prospectus, etc.).\n"
        "3. Confirm whether core financial statements are present (income "
        "   statement, balance sheet, cash flow statement).\n"
        "4. Note any data quality issues: missing sections, illegible text, "
        "   inconsistent figures, or incomplete tables.\n"
        "5. Summarise the reporting entity, period covered, and key disclosures."
    ),
    expected_output=(
        "A verification report with:\n"
        "- **Document Type**: Identified category and reporting period.\n"
        "- **Verification Status**: ✅ Valid financial document / "
        "  ❌ Not a financial document — with a brief rationale.\n"
        "- **Content Checklist**: Which financial statements are present or missing.\n"
        "- **Data Quality Notes**: Any gaps, inconsistencies, or readability issues.\n"
        "- **Document Summary**: Reporting entity, fiscal period, and scope of disclosures.\n\n"
        "Base verification strictly on actual document content. "
        "Do NOT approve a document you have not read."
    ),
    agent=financial_analyst,
    tools=[FinancialDocumentTool.read_data_tool],
    async_execution=False,
)