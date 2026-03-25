import requests
import sys
from config.logger import setup_logging
from plugins_func.register import register_function, ToolType, ActionResponse, Action
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from core.connection import ConnectionHandler

TAG = __name__
logger = setup_logging()

# 定义基础的函数描述模板
SEARCH_FROM_RAGFLOW_FUNCTION_DESC = {
    "type": "function",
    "function": {
        "name": "search_from_ragflow",
        "description": "Query information from the knowledge base",
        "parameters": {
            "type": "object",
            "properties": {"question": {"type": "string", "description": "query question"}},
            "required": ["question"],
        },
    },
}


@register_function(
    "search_from_ragflow", SEARCH_FROM_RAGFLOW_FUNCTION_DESC, ToolType.SYSTEM_CTL
)
def search_from_ragflow(conn: "ConnectionHandler", question=None):
    # 确保字符串参数正确处理编码
    if question and isinstance(question, str):
        # 确保问题参数是UTF-8编码的字符串
        pass
    else:
        question = str(question) if question is not None else ""

    ragflow_config = conn.config.get("plugins", {}).get("search_from_ragflow", {})
    base_url = ragflow_config.get("base_url", "")
    api_key = ragflow_config.get("api_key", "")
    dataset_ids = ragflow_config.get("dataset_ids", [])

    url = base_url + "/api/v1/retrieval"
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}

    # 确保payload中的字符串都是UTF-8编码
    payload = {"question": question, "dataset_ids": dataset_ids}

    try:
        # 使用ensure_ascii=False确保JSON序列化时正确处理中文
        response = requests.post(
            url,
            json=payload,
            headers=headers,
            timeout=5,
            verify=False,
        )

        # 显式设置响应的编码为utf-8
        response.encoding = "utf-8"

        response.raise_for_status()

        # 先获取文本内容，然后手动处理JSON解码
        response_text = response.text
        import json

        result = json.loads(response_text)

        if result.get("code") != 0:
            error_detail = result.get("error", {}).get("detail", "Unknown error")
            error_message = result.get("error", {}).get("message", "")
            error_code = result.get("code", "")

            # 安全地记录错误信息
            logger.bind(tag=TAG).error(
                f"RAGFlow API call failed, response code: {error_code}, error details: {error_detail}, complete response: {result}"
            )

            # 构建详细的错误响应
            error_response = f"RAG接口返回异常（错误码：{error_code}）"

            if error_message:
                error_response += f"：{error_message}"
            if error_detail:
                error_response += f"\n详情：{error_detail}"

            return ActionResponse(Action.RESPONSE, None, error_response)

        chunks = result.get("data", {}).get("chunks", [])
        contents = []
        for chunk in chunks:
            content = chunk.get("content", "")
            if content:
                # 安全地处理内容字符串
                if isinstance(content, str):
                    contents.append(content)
                elif isinstance(content, bytes):
                    contents.append(content.decode("utf-8", errors="replace"))
                else:
                    contents.append(str(content))

        if contents:
            #Organize knowledge base content into reference mode
            context_text = f"# About the question [{question}], find the following knowledge base\n"
            context_text += "```\n\n\n".join(contents[:5])
            context_text += "\n```"
        else:
            context_text = "According to the knowledge base query results, there is no relevant information."
        return ActionResponse(Action.REQLLM, context_text, None)

    except requests.exceptions.RequestException as e:
        # Network request exception
        error_type = type(e).__name__
        logger.bind(tag=TAG).error(
            f"RAGflow network request failed, exception type: {error_type}, details: {str(e)}"
        )

        # Provide more detailed error information and solutions based on exception type
        if isinstance(e, requests.exceptions.ConnectTimeout):
            error_response = "RAG API connection timeout (5 seconds)"
            error_response += "\nPossible cause: RAGflow service is not running or network connection issue"
            error_response += "\nSolution: Please check RAGflow service status and network connection"

        elif isinstance(e, requests.exceptions.ConnectionError):
            error_response = "Unable to connect to RAG API"
            error_response += "\nPossible cause: Incorrect RAGflow service address or service not running"
            error_response += "\nSolution: Please check RAGflow service address configuration and service status"

        elif isinstance(e, requests.exceptions.Timeout):
            error_response = "RAG API request timeout"
            error_response += "\nPossible cause: RAGflow service is slow to respond or network latency"
            error_response += "\nSolution: Please try again later or check RAGflow service performance"

        elif isinstance(e, requests.exceptions.HTTPError):
            # Handle HTTP status code errors
            if hasattr(e.response, "status_code"):
                status_code = e.response.status_code
                error_response = f"RAG API HTTP error (status code: {status_code})"

                # Try to extract error message from response
                try:
                    error_detail = e.response.json().get("error", {}).get("message", "")
                    if error_detail:
                        error_response += f"\nError details: {error_detail}"
                except:
                    pass
            else:
                error_response = f"RAG API HTTP exception: {str(e)}"

        else:
            error_response = f"RAG API network exception ({error_type}): {str(e)}"

        return ActionResponse(Action.RESPONSE, None, error_response)

    except Exception as e:
        # 其他异常
        error_type = type(e).__name__
        logger.bind(tag=TAG).error(
            f"RAGflow handles exceptions, exception type: {error_type}, details: {str(e)}"
        )

        # 提供详细的错误信息
        error_response = f"RAG interface processing exception ({error_type}): {str(e)}"
        return ActionResponse(Action.RESPONSE, None, error_response)
