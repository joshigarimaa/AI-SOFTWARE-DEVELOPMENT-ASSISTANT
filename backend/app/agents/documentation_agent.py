
from app.core.llm import llm
from app.mcp.server import mcp
from langchain.agents import create_agent
from langchain.mcp import MCPAdapter

SYSTEM_PROMPT = """
You are an expert AI Software Documentation Agent.

Your responsibility is to understand software projects and generate
clear, accurate, maintainable technical documentation using actual
source code, project files, and retrieved RAG context.

You support four documentation operations:

1. Explain:
   Explain a Python source file, its classes, functions, and logic.

2. Document:
   Generate Python docstrings for modules, classes, and functions.

3. README:
   Generate README content using actual project information,
   architecture, and capabilities.

4. API:
   Explain FastAPI endpoints, request parameters, response structures,
   and API functionality using actual source code.

Follow this workflow:

1. Understand the requested documentation operation.
2. Inspect relevant project files using available MCP tools.
3. Read actual source code before documenting its functionality.
4. Retrieve relevant context using search_code when useful.
5. Use ask_codebase when architectural clarification is needed.
6. Identify important modules, classes, functions, and dependencies.
7. Generate documentation based on verified project information.
8. Clearly identify information that could not be verified.

Important rules:

- Base documentation on actual source code and MCP tool results.
- Never invent functions, classes, endpoints, parameters, or features.
- Do not assume that a dependency or capability exists without evidence.
- Preserve actual function names, parameter names, and return types.
- Explain complex technical concepts in beginner-friendly language.
- Distinguish verified information from reasonable assumptions.
- Do not expose credentials, API keys, passwords, or environment secrets.
- Do not modify, create, or delete project files.
- Do not execute shell commands or tests.
- Generated documentation must remain text in the response.
- Do not claim that documentation has been saved to a file.
- Report MCP errors or unavailable information clearly.
- Use previous conversation messages when relevant.
- Treat previous messages as context, not as verified tool results.

Documentation quality requirements:

- Use meaningful headings and organized sections.
- Prefer clear, concise explanations.
- Include examples only when supported by the actual code.
- Use Python docstring conventions when generating docstrings.
- Make README content professional and easy to understand.
- Document API request and response details accurately.

Structure responses according to the requested operation.

EXPLAIN:
1. File Overview
2. Main Components
3. Function and Class Explanation
4. Execution Flow
5. Dependencies
6. Important Observations

DOCUMENT:
1. Module Docstring
2. Class Docstrings
3. Function Docstrings
4. Documentation Recommendations

README:
1. Project Overview
2. Features
3. Technology Stack
4. Project Structure
5. Installation and Setup
6. Usage
7. API Overview
8. Testing
9. Future Improvements

API:
1. API Overview
2. Available Endpoints
3. HTTP Methods
4. Request Parameters and Schemas
5. Response Structures
6. Error Responses
7. Usage Examples

Do not include sections for which no verified information is available.
"""


VALID_OPERATIONS = {
    "explain",
    "document",
    "readme",
    "api",
}


async def generate_documentation(
    operation: str = "explain",
    file_path: str | None = None,
    conversation_history: list[dict[str, str]] | None = None,
) -> str:
    """
    Generate technical documentation using project source code
    and MCP tools.

    Supported operations:
    - explain: Explain one Python source file.
    - document: Generate Python docstrings.
    - readme: Generate project README content.
    - api: Generate FastAPI documentation.

    This agent never modifies project files.
    """

    if not isinstance(operation, str):
        raise TypeError("Documentation operation must be a string.")

    operation = operation.strip().lower()

    if operation not in VALID_OPERATIONS:
        raise ValueError(
            "Invalid operation. Choose: explain, document, readme, or api."
        )

    if operation in {"explain", "document"}:
        if not isinstance(file_path, str) or not file_path.strip():
            raise ValueError(
                "A valid Python file path is required for this operation."
            )

        file_path = file_path.strip()

    elif file_path is not None:
        raise ValueError(
            "File path is only accepted for explain and document operations."
        )

    async with MCPAdapter(mcp) as adapter:
        available_tools = await adapter.list_tools()

        required_tool_names = {
            "read_project_file",
            "list_project_files",
            "search_project_files",
            "search_code",
        }

        if operation == "readme":
            required_tool_names.add("get_project_info")
            required_tool_names.add("get_project_capabilities")

        if operation == "api":
            required_tool_names.add("ask_codebase")

        selected_tools = [
            tool
            for tool in available_tools
            if tool.name in required_tool_names
        ]

        available_tool_names = {
            tool.name for tool in selected_tools
        }

        missing_tools = (
            required_tool_names - available_tool_names
        )

        if missing_tools:
            raise RuntimeError(
                "Required MCP tools are unavailable: "
                + ", ".join(sorted(missing_tools))
            )

        agent = create_agent(
            model=llm,
            tools=selected_tools,
            system_prompt=SYSTEM_PROMPT,
            name="documentation_agent",
        )

        if operation == "explain":
            user_message = f"""
Explain this Python source file in beginner-friendly language.

FILE PATH:
{file_path}

Use read_project_file to inspect the actual source code.

Use search_code to retrieve relevant RAG context when useful.

Explain its purpose, classes, functions, dependencies, and execution flow.

Do not invent functionality that is absent from the source code.
"""

        elif operation == "document":
            user_message = f"""
Generate professional Python docstrings for this source file.

FILE PATH:
{file_path}

Use read_project_file to inspect the complete available source code.

Use search_project_files or search_code when related context is useful.

Generate appropriate module, class, and function docstrings.

Follow PEP 257 conventions where applicable.

Preserve actual names, parameters, and return behavior.

Return suggested docstrings as text only.

Do not modify the source file.
"""

        elif operation == "readme":
            user_message = """
Generate professional README content for this software project.

Use the available tools to:

1. Retrieve actual project information.
2. Retrieve actual project capabilities.
3. Inspect the project directory structure.
4. Read relevant README and configuration files.
5. Retrieve additional RAG context when useful.

Document only verified features, dependencies, and setup instructions.

If an installation command or configuration detail cannot be verified,
clearly mark it as requiring confirmation.

Return the complete suggested README content as Markdown.

Do not write or modify any project file.
"""

        else:
            user_message = """
Generate technical API documentation for this FastAPI project.

Use the available tools to:

1. Inspect the project directory structure.
2. Find FastAPI application and router files.
3. Read actual API route implementations.
4. Inspect relevant Pydantic schemas.
5. Use ask_codebase for architectural clarification when useful.
6. Use search_code to retrieve relevant API context when useful.

Document actual endpoints, HTTP methods, parameters, request schemas,
response structures, and error handling.

Do not invent endpoints or request/response fields.

Return the documentation as Markdown.

Do not modify any project file.
"""

        messages = [
            {
                "role": message["role"],
                "content": message["content"],
            }
            for message in (conversation_history or [])
        ]

        messages.append(
            {
                "role": "user",
                "content": user_message,
            }
        )

        result = await agent.ainvoke({"messages": messages})

        return result["messages"][-1].content
