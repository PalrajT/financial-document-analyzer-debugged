## Importing libraries and files
import os
from dotenv import load_dotenv
load_dotenv()

# BUG-FIX 3: Removed `from crewai_tools import tools` — 'tools' does not exist
# as a module in crewai_tools; it caused an ImportError at startup.
from crewai.tools import tool                      # correct crewai decorator
from crewai_tools import SerperDevTool

# BUG-FIX 5: 'Pdf' was never imported anywhere — caused NameError at runtime.
# Replaced with pypdf.PdfReader, which is a real, lightweight PDF reader.
from pypdf import PdfReader

## Creating search tool
search_tool = SerperDevTool()

# BUG-FIX 4 (a): read_data_tool was a bare async class-method with no @tool
# decorator, so CrewAI never recognised it as an agent tool.
# Fix: promote it to a module-level @tool-decorated function (sync is fine
# because pypdf I/O is fast; CrewAI handles async wrapping when needed).
@tool("Read Financial Document")
def read_financial_document(path: str = "data/sample.pdf") -> str:
    """Read and extract the full text content of a PDF financial document.

    Args:
        path: File-system path to the PDF file to read.

    Returns:
        Cleaned, concatenated text of every page in the document.
    """
    # BUG-FIX 5 (continued): use PdfReader instead of the undefined Pdf class.
    try:
        reader = PdfReader(path)
        full_report = ""
        for page in reader.pages:
            content = page.extract_text() or ""
            # Normalise consecutive blank lines while preserving structure
            while "\n\n" in content:
                content = content.replace("\n\n", "\n")
            full_report += content + "\n"
        return full_report.strip() or "No readable text found in document."
    except Exception as exc:
        return f"Error reading document at '{path}': {exc}"


## Thin compatibility wrapper so existing imports keep working
class FinancialDocumentTool:
    # read_data_tool is now the properly-decorated module-level function above
    read_data_tool = read_financial_document


## Creating Investment Analysis Tool
class InvestmentTool:
    @staticmethod
    def analyze_investment_tool(financial_document_data: str) -> str:
        """Normalise and pre-process raw financial document text."""
        if not financial_document_data:
            return "No financial data provided for analysis."
        # Collapse runs of whitespace into single spaces
        return " ".join(financial_document_data.split())


## Creating Risk Assessment Tool
class RiskTool:
    @staticmethod
    def create_risk_assessment_tool(financial_document_data: str) -> str:
        """Pre-process financial document text for risk assessment."""
        if not financial_document_data:
            return "No financial data provided for risk assessment."
        return financial_document_data.strip()