"""Adapte Chat Completions Groq au protocole interne de l'assistant existant."""

from types import SimpleNamespace

from groq import Groq

DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"


class GroqBackend:
    """La boucle agent reste commune ; les formats HTTP restent propres à chaque API."""

    def __init__(self, api_key: str, client=None):
        self.client = client if client is not None else Groq(
            api_key=api_key, timeout=30.0, max_retries=0
        )
        self.responses = self

    def create(self, *, model, instructions, input, tools, tool_choice, **_unused):
        messages = [{"role": "system", "content": instructions}]
        for item in input:
            if isinstance(item, dict):
                if item.get("type") == "function_call_output":
                    messages.append({"role": "tool", "tool_call_id": item["call_id"],
                                     "content": item["output"]})
                else:
                    messages.append(item)
            elif item.type == "message":
                messages.append(item.chat_message)
            # Les function_call sont déjà inclus dans le message assistant Groq.

        # Groq utilise un objet function imbriqué. La validation stricte reste
        # exécutée localement ; aucun strict serveur non supporté n'est envoyé.
        groq_tools = [{"type": "function", "function": {
            "name": tool["name"], "description": tool["description"],
            "parameters": tool["parameters"],
        }} for tool in tools]
        # Sans outil (relecture), ni tools ni tool_choice : l'API refuse tool_choice seul.
        tool_options = {"tools": groq_tools, "tool_choice": tool_choice} if groq_tools else {}
        completion = self.client.chat.completions.create(
            model=model, messages=messages, max_completion_tokens=2500, **tool_options,
        )
        choice = completion.choices[0]
        message = choice.message
        calls = message.tool_calls or []
        chat_message = {"role": "assistant", "content": message.content}
        if calls:
            chat_message["tool_calls"] = [
                {"id": call.id, "type": "function", "function": {
                    "name": call.function.name, "arguments": call.function.arguments,
                }} for call in calls
            ]
        output = [SimpleNamespace(type="message", chat_message=chat_message)]
        output.extend(SimpleNamespace(
            type="function_call", name=call.function.name,
            arguments=call.function.arguments, call_id=call.id,
        ) for call in calls)
        return SimpleNamespace(
            output=output, output_text=message.content or "",
            status="completed" if choice.finish_reason in {"stop", "tool_calls"} else "incomplete",
            usage=getattr(completion, "usage", None),  # prompt_tokens, completion_tokens
        )
