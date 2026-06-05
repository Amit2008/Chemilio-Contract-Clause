import json
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.core.config import Settings
from app.schemas.extraction import Clause, LLMExtractionResult


EXTRACTION_PROMPT = """You extract clauses from legal contracts.

Outcome:
Return every substantive legal clause in the provided contract text. A clause is a section, numbered paragraph, heading-led provision, schedule provision, or standalone legal obligation/right/remedy. Preserve the original wording.

Rules:
- Do not invent clauses or summarize instead of extracting.
- Each clause text must be copied from the document text, except normalize whitespace.
- Include boilerplate and schedules if they contain legal obligations, rights, definitions, warranties, limitations, termination, payment, governing law, confidentiality, IP, data/privacy, liability, indemnity, dispute resolution, notices, assignment, amendments, or signatures.
- If a clause spans pages, keep it as one clause.
- If boundaries are ambiguous, prefer fewer larger clauses over splitting sentences too aggressively.
- Use clause_type as a short business/legal category, e.g. definitions, payment, confidentiality, termination, liability, governing_law, miscellaneous, signature, unknown.
- Return concise clause objects with only id, title, type, and original clause text.

Document:
{document_text}
"""


class LLMClause(BaseModel):
    model_config = ConfigDict(extra="forbid")

    clause_id: int = Field(ge=1)
    title: str | None
    clause_type: str = Field(min_length=1)
    text: str = Field(min_length=1)

    def to_clause(self) -> Clause:
        return Clause.model_validate(self.model_dump())


class LLMExtractionOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    clauses: list[LLMClause]

    def to_result(self) -> LLMExtractionResult:
        return LLMExtractionResult(clauses=[clause.to_clause() for clause in self.clauses])


class LLMExtractionError(RuntimeError):
    pass


class OpenAIClauseExtractor:
    def __init__(self, settings: Settings):
        self.settings = settings

    def extract(self, document_text: str) -> LLMExtractionResult:
        if not self.settings.openai_api_key:
            raise LLMExtractionError("OPENAI_API_KEY is required for LLM extraction.")

        try:
            from openai import OpenAI
        except ImportError as exc:
            raise LLMExtractionError("The openai package is required for LLM extraction.") from exc

        client = OpenAI(api_key=self.settings.openai_api_key)
        prompt = EXTRACTION_PROMPT.format(document_text=document_text)

        try:
            return self._extract_with_parse(client, prompt)
        except Exception as parse_exc:
            try:
                return self._extract_with_json_schema(client, prompt)
            except Exception as schema_exc:
                raise LLMExtractionError(
                    f"OpenAI extraction failed: {schema_exc}"
                ) from parse_exc

    def _extract_with_parse(self, client: Any, prompt: str) -> LLMExtractionResult:
        kwargs = self._response_kwargs(prompt, text_format=LLMExtractionOutput)
        try:
            response = client.responses.parse(**kwargs)
        except Exception as exc:
            if "reasoning.effort" not in str(exc):
                raise
            kwargs.pop("reasoning", None)
            response = client.responses.parse(**kwargs)
        parsed = response.output_parsed
        if parsed is None:
            raise LLMExtractionError("OpenAI returned no parsed output.")
        return parsed.to_result()

    def _extract_with_json_schema(self, client: Any, prompt: str) -> LLMExtractionResult:
        kwargs = self._response_kwargs(
            prompt,
            text={
                "format": {
                    "type": "json_schema",
                    "name": "contract_clause_extraction",
                    "schema": LLMExtractionOutput.model_json_schema(),
                    "strict": True,
                }
            },
        )
        try:
            response = client.responses.create(**kwargs)
        except Exception as exc:
            if "reasoning.effort" not in str(exc):
                raise
            kwargs.pop("reasoning", None)
            response = client.responses.create(**kwargs)
        output_text = getattr(response, "output_text", None)
        if not output_text:
            raise LLMExtractionError("OpenAI returned no output text.")
        parsed = LLMExtractionOutput.model_validate(json.loads(output_text))
        return parsed.to_result()

    def _response_kwargs(self, prompt: str, **extra: Any) -> dict[str, Any]:
        kwargs: dict[str, Any] = {
            "model": self.settings.openai_model,
            "input": prompt,
            **extra,
        }
        if self.settings.openai_model.startswith("gpt-5") and self.settings.openai_reasoning_effort:
            kwargs["reasoning"] = {"effort": self.settings.openai_reasoning_effort}
        return kwargs
