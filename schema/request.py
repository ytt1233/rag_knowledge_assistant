from pydantic import BaseModel
from schema.response import SearchResultResponse


class ChatRequest(BaseModel):
    query: str
    top_k: int = 5
    rerank_top_k: int = 5
    filters: dict[str, str] | str | None = None

class SearchRequest(BaseModel):

    query: str

    top_k: int = 5

    rerank_top_k: int = 5

    filters: dict[str, str] | str | None = None

#免责和释义的结果
class AnswerRequest(BaseModel):

    query: str

    exclusion_results: list[SearchResultResponse]
    
    definition_results: list[SearchResultResponse]

#责任和释义的结果
class ResponsibilityAnswerRequest(BaseModel):

    query: str

    responsibility_results: list[SearchResultResponse]
    
    definition_results: list[SearchResultResponse]