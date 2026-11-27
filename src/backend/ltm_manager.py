import json
import os
import shutil
import logging

class LtmManager:
    def __init__(self, filepath=None):
        if filepath is None:
            self.filepath = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "akai_brain", "long_term_memory.json"))
        else:
            self.filepath = os.path.abspath(filepath)
        self.memory = {
            "next_id": 1,
            "contexto_general": [],
            "reglas": [],
            "contexto_usuario": []
        }
        self.logger = logging.getLogger("LtmManager")
        self._load_memory()

    def _load_memory(self):
        if os.path.exists(self.filepath):
            try:
                # Backup automatico al arrancar
                backup_path = f"{self.filepath}.bak"
                shutil.copyfile(self.filepath, backup_path)
                
                with open(self.filepath, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    # Merge with defaults in case of missing keys
                    for k, v in self.memory.items():
                        if k not in data:
                            data[k] = v
                    self.memory = data
            except Exception as e:
                self.logger.error(f"Error loading LTM: {e}")
                # Si falla cargar el archivo principal, intentar recuperar desde el backup
                backup_path = f"{self.filepath}.bak"
                if os.path.exists(backup_path):
                    try:
                        with open(backup_path, 'r', encoding='utf-8') as f:
                            self.memory = json.load(f)
                    except Exception as be:
                        self.logger.error(f"Error loading LTM backup: {be}")
        else:
            self._save_memory()

    def _save_memory(self):
        try:
            with open(self.filepath, 'w', encoding='utf-8') as f:
                json.dump(self.memory, f, indent=4, ensure_ascii=False)
        except Exception as e:
            self.logger.error(f"Error saving LTM: {e}")

    def add_memory(self, category: str, title: str, content: str) -> str:
        if category not in ["contexto_general", "reglas", "contexto_usuario"]:
            # Fallback or default category
            category = "contexto_general"
            
        mem_id = self.memory["next_id"]
        self.memory["next_id"] += 1
        
        self.memory[category].append({
            "id": mem_id,
            "title": title,
            "content": content
        })
        self._save_memory()
        return f"Recuerdo '{title}' añadido con éxito en '{category}' (ID: {mem_id})."

    def delete_memory(self, memory_id: int) -> str:
        for cat in ["contexto_general", "reglas", "contexto_usuario"]:
            for item in self.memory[cat]:
                if item["id"] == memory_id:
                    self.memory[cat].remove(item)
                    self._save_memory()
                    return f"Recuerdo con ID {memory_id} eliminado exitosamente."
        return f"No se encontró un recuerdo con ID {memory_id}."

    def edit_memory(self, memory_id: int, new_content: str) -> str:
        for cat in ["contexto_general", "reglas", "contexto_usuario"]:
            for item in self.memory[cat]:
                if item["id"] == memory_id:
                    item["content"] = new_content
                    self._save_memory()
                    return f"Recuerdo con ID {memory_id} editado exitosamente."
        return f"No se encontró un recuerdo con ID {memory_id}."

    def get_formatted_context(self) -> str:
        lines = []
        for cat in ["contexto_general", "reglas", "contexto_usuario"]:
            if self.memory[cat]:
                lines.append(f"--- {cat.replace('_', ' ').upper()} ---")
                for item in self.memory[cat]:
                    lines.append(f"ID {item['id']}: {item['title']} - {item['content']}")
        
        return "\n".join(lines) if lines else "No hay recuerdos en la memoria a largo plazo."

    def get_display_context(self) -> str:
        lines = ["## Memoria a Largo Plazo\n"]
        empty = True
        
        category_names = {
            "contexto_general": "Contexto General",
            "reglas": "Reglas del Sistema",
            "contexto_usuario": "Contexto del Usuario"
        }
        
        for cat, display_name in category_names.items():
            if self.memory[cat]:
                empty = False
                lines.append(f"### {display_name}")
                for item in self.memory[cat]:
                    lines.append(f"- **[ID: {item['id']}] {item['title']}**: {item['content']}")
                lines.append("")
                
        if empty:
            return "## Memoria a Largo Plazo\nNo hay recuerdos almacenados."
        return "\n".join(lines)
