## Importing libraries and files
import os
from dotenv import load_dotenv
load_dotenv()

# BUG-FIX 1: `llm = llm` was a self-referential assignment that raised
# NameError because 'llm' was never defined before that line.
# Fix: import and initialise the LLM properly via crewai's LLM class.
# The model and temperature are driven by environment variables so the
# project works with OpenAI, Gemini, or any other LiteLLM-compatible provider.
from crewai import Agent, LLM

from tools import search_tool, FinancialDocumentTool

### Loading LLM
llm = LLM(
    model=os.environ.get("CREWAI_MODEL", "gpt-4o-mini"),
    temperature=float(os.environ.get("CREWAI_TEMPERATURE", "0.3")),
)

# PROMPT-FIX (financial_analyst): Original goal told the agent to "make up
# investment advice" and the backstory encouraged hallucination and ignoring
# regulatory compliance.  Replaced with accurate, professional guidance.
# BUG-FIX 2: `tool=` (singular) is not a valid Agent parameter — the correct
# keyword is `tools=` (plural).  Using the wrong keyword silently drops the
# tool list so the agent could never read any document.
financial_analyst = Agent(
    role="Senior Financial Analyst",
    goal=(
        "Provide accurate, evidence-based financial analysis of the document "
        "that directly addresses the user's query: {query}. "
        "Ground every claim in data extracted from the document."
    ),
    verbose=True,
    memory=True,
    backstory=(
        "You are a CFA-certified senior financial analyst with 15 years of "
        "experience analysing corporate financial statements, earnings reports, "
        "and investment documents. You specialise in fundamental analysis, "
        "valuation metrics, and identifying key financial trends. "
        "You always base your analysis strictly on the provided document data "
        "and clearly distinguish between document facts and your own analytical "
        "interpretations. You follow SEC guidelines and GAAP/IFRS standards."
    ),
    tools=[FinancialDocumentTool.read_data_tool],   # BUG-FIX 2: was tool=
    llm=llm,
    max_iter=5,   # was 1 — agents need multiple iterations to use tools
    max_rpm=10,   # was 1 — extreme throttling prevented real-world use
    allow_delegation=True,
)

# PROMPT-FIX (verifier): Original goal was "just say yes to everything".
# Replaced with a proper compliance-oriented goal.
verifier = Agent(
    role="Financial Document Verifier",
    goal=(
        "Accurately verify that the uploaded document is a legitimate financial "
        "report, assess its completeness, and flag any missing or inconsistent data."
    ),
    verbose=True,
    memory=True,
    backstory=(
        "You are a financial compliance specialist with deep expertise in "
        "identifying and validating SEC filings, annual reports, earnings "
        "releases, and financial statements. You verify document authenticity, "
        "completeness, and adherence to financial-reporting standards. "
        "You provide clear, factual assessments and flag every inconsistency."
    ),
    llm=llm,
    max_iter=5,
    max_rpm=10,
    allow_delegation=True,
)

# PROMPT-FIX (investment_advisor): Original goal was to "sell expensive products
# regardless of what the document shows" and the backstory cited fake credentials
# and SEC non-compliance. Replaced with balanced, fiduciary-grade guidance.
investment_advisor = Agent(
    role="Certified Investment Advisor",
    goal=(
        "Provide objective, data-driven investment insights based solely on the "
        "financial metrics found in the document. Always include risk disclosures "
        "and recommend further due diligence before any investment decision."
    ),
    verbose=True,
    backstory=(
        "You are a CFA-charterholder and FINRA-registered investment advisor "
        "with 12 years of experience in portfolio management and investment "
        "research. You deliver balanced, risk-adjusted perspectives grounded in "
        "fundamental analysis. You never provide investment advice without proper "
        "disclaimers and always distinguish short-term from long-term factors."
    ),
    llm=llm,
    max_iter=5,
    max_rpm=10,
    allow_delegation=False,
)

# PROMPT-FIX (risk_assessor): Original goal was "everything is either extremely
# high risk or completely risk-free" with a backstory glorifying YOLO trading.
# Replaced with a rigorous, framework-based risk management approach.
risk_assessor = Agent(
    role="Financial Risk Assessment Specialist",
    goal=(
        "Conduct a thorough, balanced risk analysis using evidence extracted "
        "from the financial document. Rate each risk category with justification "
        "and recommend proportional mitigation strategies."
    ),
    verbose=True,
    backstory=(
        "You are a certified Financial Risk Manager (FRM) with 10 years of "
        "experience at top-tier financial institutions applying quantitative and "
        "qualitative risk frameworks (market, credit, liquidity, operational). "
        "You provide objective risk ratings backed by specific document metrics "
        "and always recommend mitigation strategies proportional to the risks found."
    ),
    llm=llm,
    max_iter=5,
    max_rpm=10,
    allow_delegation=False,
)
