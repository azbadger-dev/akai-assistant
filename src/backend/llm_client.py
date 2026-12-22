import os
import json
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

class LlmClient:
    def __init__(self):
        self.api_key = os.getenv("GROQ_API_KEY")
        self.client = Groq(api_key=self.api_key) if self.api_key and self.api_key != "TU_API_KEY_AQUI" else None

    def parse_command(self, text, context_list=None):
        if not self.client:
            print("[LlmClient] ERROR: Falta configurar GROQ_API_KEY en el archivo .env")
            return None
            
        context_str = ""
        if context_list:
            context_str = "CONTEXTO ACTUAL (Archivos en pantalla):\n"
            for i, res in enumerate(context_list):
                context_str += f"Ãndice {i}: {res}\n"
            
        prompt = f"""
        Eres el motor lÃ³gico de un asistente de sistema operativo (Akai).
        Tu tarea es interpretar el siguiente comando de voz del usuario.
        
        Comando: "{text}"
        
        {context_str}
        
        REGLAS DE INFERENCIA DE ACCIONES:
        1. Si el usuario pide BUSCAR un archivo por todo el sistema, la acciÃ³n es "search".
        2. Si el usuario pide ABRIR o CONFIRMA abrir un archivo del contexto (ej. "sÃ­", "abre el primero"), la acciÃ³n es "open". Identifica el Ã­ndice.
        3. Si pide CANCELAR, la acciÃ³n es "cancel".
        4. Si el usuario hace una pregunta, charla de forma natural, o la peticiÃ³n no encaja en acciones del sistema, la acciÃ³n es "chat".
        5. Si pide TAMAÃ‘O, FECHA, o METADATA de un archivo/ruta (ej. del contexto o ruta especÃ­fica), la acciÃ³n es "metadata".
        6. Si pide ELIMINAR, BORRAR, o MANDAR A LA PAPELERA, la acciÃ³n es "eliminar".
        7. Si pide LISTAR, VER CONTENIDO de un directorio, la acciÃ³n es "listar".
        8. Si pide BUSCAR UN PROGRAMA PARA ABRIRLO o buscar en el MENÃš DE INICIO, la acciÃ³n es "start_menu".
        9. Si pide CERRAR LA VENTANA, ESCONDERSE, DORMIR o PONERSE EN MODO DE ESPERA, la acciÃ³n es "stand_by".
        10. Si el usuario pide AÃ‘ADIR o GUARDAR un recuerdo, conocimiento, regla o contexto sobre sÃ­ mismo o sobre el sistema, la acciÃ³n es "ltm_add".
        11. Si el usuario pide ELIMINAR, OLVIDAR o BORRAR un recuerdo especÃ­fico o por ID, la acciÃ³n es "ltm_delete".
        12. Si el usuario pide EDITAR, ACTUALIZAR o MODIFICAR un recuerdo, la acciÃ³n es "ltm_edit".
        13. Si el usuario pide LISTAR, VER o MOSTRAR la memoria, sus recuerdos o las reglas guardadas, la acciÃ³n es "ltm_list".
        
        REGLAS DE INFERENCIA DE DISCOS/RUTAS Y LTM:
        - Para "search", deduce "C:" o "D:" segÃºn el usuario lo pida.
        - Para "metadata", "eliminar", "listar", "open", si el usuario se refiere a un resultado anterior, usa "target_index" (0-indexed). IMPORTANTE: Si el usuario usa nÃºmeros ordinales ("primero", "tercera") o cardinales ("archivo 10", "el 5"), deduce el Ã­ndice restÃ¡ndole 1 (ej. "tercera" -> 2).
        - Si el usuario menciona una "unidad" o "disco" (ej. "unidad D", "disco C") sin especificar archivo, la acciÃ³n es "listar" y el "path" es la ruta raÃ­z exacta (ej. "D:\\", "C:\\").
        - Si el usuario menciona "en ESA RUTA", "en la misma carpeta" o similar, busca la ruta literal en el contexto o historial y colÃ³cala EXACTAMENTE en el campo "path". Si menciona un archivo, ponlo en "filename".
        - Para "start_menu", extrae el nombre de programa en "query".
        - Para LTM ("ltm_add", "ltm_edit"): extrae la categorÃ­a en "ltm_category" ("contexto_general", "reglas" o "contexto_usuario"), un tÃ­tulo breve en "ltm_title" y el contenido detallado en "ltm_content".
        - Para LTM ("ltm_delete", "ltm_edit"): extrae el ID del recuerdo en "ltm_id". Si no se menciona un ID explÃ­cito, intenta inferirlo de comandos anteriores, de lo contrario devuelve -1.
        
        Devuelve ÃšNICAMENTE un objeto JSON vÃ¡lido con estas claves:
        - "action": "search" | "open" | "cancel" | "chat" | "metadata" | "eliminar" | "listar" | "start_menu" | "stand_by" | "ltm_add" | "ltm_delete" | "ltm_edit" | "ltm_list"
        - "target_index": NÃºmero entero del Ã­ndice (si aplica), o -1.
        - "filename": Nombre del archivo a buscar (si aplica), o "".
        - "path": Ruta absoluta (si aplica), o "".
        - "ext": ExtensiÃ³n inferida, o "".
        - "query": Nombre de programa o bÃºsqueda (si aplica), o "".
        - "ltm_category": "contexto_general" | "reglas" | "contexto_usuario" (o "").
        - "ltm_title": TÃ­tulo resumido para el recuerdo (o "").
        - "ltm_content": Contenido completo a recordar o modificar (o "").
        - "ltm_id": ID numÃ©rico del recuerdo a borrar/editar, o -1.
        
        Responde estrictamente con el JSON.
        """
        
        try:
            print("[LlmClient] Consultando a Groq para parse_command...")
            response = self.client.chat.completions.create(
                messages=[
                    {"role": "system", "content": "You are a JSON generating system. Always respond with a valid JSON object."},
                    {"role": "user", "content": prompt}
                ],
                model="openai/gpt-oss-120b",
                temperature=0.0,
                response_format={"type": "json_object"}
            )
            
            result_text = response.choices[0].message.content
            print(f"[LlmClient] Groq parseÃ³: {result_text}")
            return json.loads(result_text)
        except Exception as e:
            err_str = str(e)
            print(f"[LlmClient] Error de API / Parseo: {e}")
            if "Rate limit reached" in err_str or "rate_limit_exceeded" in err_str:
                import re
                match = re.search(r"try again in ([0-9]+m[0-9.]+s)", err_str)
                wait_time = match.group(1) if match else "unos minutos"
                wait_time_es = wait_time.replace("m", " minutos y ").replace("s", " segundos")
                wait_time_es = re.sub(r"\.[0-9]+", "", wait_time_es)
                return {"action": "rate_limit", "wait_time": wait_time_es}
            return None

    def generate_chat_response(self, history: list, ltm_context_str: str = "") -> dict:
        """
        Toma el historial (lista de diccionarios con "role" y "content") y devuelve un dict parseado del JSON.
        Se le pasa ltm_context_str para inyectarlo en el SystemPrompt.
        """
        default_resp = {"voz": "Lo siento, tuve un problema interno de conexiÃ³n.", "texto_orbe": "Error interno", "espera_respuesta": False, "modulo_izquierdo": ""}
        if not self.client:
            return default_resp
            
        messages = []
        for msg in history:
            role = msg["role"]
            content = msg["content"]
            
            if role == "SystemPrompt":
                full_content = content
                if ltm_context_str:
                    full_content += f"\n\n--- MEMORIA A LARGO PLAZO (LTM) ---\n{ltm_context_str}\n-----------------------------------"
                messages.append({"role": "system", "content": full_content})
            elif role == "Usuario":
                messages.append({"role": "user", "content": content})
            elif role == "Akai":
                if isinstance(content, dict):
                    messages.append({"role": "assistant", "content": json.dumps(content)})
                else:
                    messages.append({"role": "assistant", "content": content})
            elif role == "Sistema/Resultados":
                messages.append({"role": "system", "content": f"[Resultado del Sistema]: {content}"})
        
        messages.append({"role": "system", "content": "REGLA ESTRICTA FINAL: Responde ÃšNICAMENTE con un objeto JSON vÃ¡lido. Estructura obligatoria: {\"voz\": \"Texto breve TTS\", \"texto_orbe\": \"Texto corto visual\", \"espera_respuesta\": true/false (true SOLO si haces pregunta, false si completaste tarea y el usuario no debe responder), \"modulo_izquierdo\": \"Markdown con ### tÃ­tulo, listas SIEMPRE NUMERADAS (1., 2., 3...) y negritas. EnvÃ­a string vacÃ­o '' si no hay info nueva visual.\"}. NUNCA inventes archivos. Si confirmas que listas o abres unidades/discos (ej. unidad D), refiÃ©rete a la ruta raÃ­z (ej. D:\\)."})
        
        try:
            response = self.client.chat.completions.create(
                messages=messages,
                model="openai/gpt-oss-120b", 
                temperature=0.7,
                max_tokens=2048,
                response_format={"type": "json_object"}
            )
            resp_content = response.choices[0].message.content.strip()
            print(f"[LlmClient] Groq chat generÃ³: {resp_content}")
            return json.loads(resp_content)
        except json.JSONDecodeError:
            print("[LlmClient] Error decodificando JSON, fallback a texto crudo.")
            return {"voz": "Hubo un error de formato al procesar la respuesta.", "texto_orbe": "Error", "espera_respuesta": False, "modulo_izquierdo": ""}
        except Exception as e:
            err_str = str(e)
            print(f"[LlmClient] Error en chat: {e}")
            if "Rate limit reached" in err_str or "rate_limit_exceeded" in err_str:
                import re
                match = re.search(r"try again in ([0-9]+m[0-9.]+s)", err_str)
                wait_time = match.group(1) if match else "unos minutos"
                wait_time_es = wait_time.replace("m", " minutos y ").replace("s", " segundos")
                wait_time_es = re.sub(r"\.[0-9]+", "", wait_time_es)
                return {"voz": f"Lo siento, me he quedado sin tokens. Por favor, espera {wait_time_es} para volver a hablar conmigo.", "texto_orbe": "Sin tokens", "espera_respuesta": False, "modulo_izquierdo": ""}
            return default_resp

