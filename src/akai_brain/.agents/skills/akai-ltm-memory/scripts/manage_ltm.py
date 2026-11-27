#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
manage_ltm.py — Script determinista para operaciones CRUD sobre la memoria a largo plazo (LTM).
Opera sobre long_term_memory.json con backup automático previo (.bak) y preservación de esquema.
Pertenece a la Skill 'akai-ltm-memory'.
"""

import argparse
import json
import os
import shutil
import sys
from typing import Any, Dict

VALID_CATEGORIES = ["contexto_usuario", "reglas", "contexto_general"]

def get_ltm_path() -> str:
    """Resuelve la ruta absoluta hacia long_term_memory.json dentro de src/akai_brain/."""
    # Ubicación del script: src/akai_brain/.agents/skills/akai-ltm-memory/scripts/
    script_dir = os.path.dirname(os.path.abspath(__file__))
    # 1: akai-ltm-memory, 2: skills, 3: .agents, 4: src/akai_brain
    brain_dir = os.path.abspath(os.path.join(script_dir, "..", "..", "..", ".."))
    ltm_path = os.path.join(brain_dir, "long_term_memory.json")
    if os.path.exists(ltm_path):
        return ltm_path
    if os.path.exists("long_term_memory.json"):
        return os.path.abspath("long_term_memory.json")
    return ltm_path

def load_data(filepath: str) -> Dict[str, Any]:
    default_schema = {
        "next_id": 1,
        "contexto_general": [],
        "reglas": [],
        "contexto_usuario": []
    }
    if not os.path.exists(filepath):
        return default_schema

    try:
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
            for k, v in default_schema.items():
                if k not in data:
                    data[k] = v
            return data
    except Exception:
        backup = f"{filepath}.bak"
        if os.path.exists(backup):
            try:
                with open(backup, "r", encoding="utf-8") as bf:
                    return json.load(bf)
            except Exception:
                pass
        return default_schema

def save_data(filepath: str, data: Dict[str, Any]) -> bool:
    try:
        # Generar backup .bak
        if os.path.exists(filepath):
            shutil.copyfile(filepath, f"{filepath}.bak")

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4, ensure_ascii=False)
        return True
    except Exception as e:
        print(json.dumps({"status": "error", "message": f"Error guardando LTM: {str(e)}"}, ensure_ascii=False))
        return False

def action_add(args, ltm_path: str):
    category = args.category if args.category in VALID_CATEGORIES else "contexto_usuario"
    title = (args.title or "Sin título").strip()
    content = (args.content or "").strip()

    if not content:
        print(json.dumps({"status": "error", "message": "El campo --content es obligatorio para add."}, ensure_ascii=False))
        sys.exit(1)

    data = load_data(ltm_path)
    mem_id = data.get("next_id", 1)
    data["next_id"] = mem_id + 1

    new_item = {
        "id": mem_id,
        "title": title,
        "content": content
    }
    data[category].append(new_item)

    if save_data(ltm_path, data):
        output = {
            "status": "ok",
            "message": f"Recuerdo '{title}' añadido exitosamente con ID {mem_id}.",
            "item": new_item,
            "category": category
        }
        print(json.dumps(output, ensure_ascii=False))
        sys.exit(0)
    sys.exit(1)

def action_get(args, ltm_path: str):
    data = load_data(ltm_path)
    target_id = args.id
    target_cat = args.category

    results = []
    categories = [target_cat] if target_cat in VALID_CATEGORIES else VALID_CATEGORIES

    for cat in categories:
        for item in data.get(cat, []):
            if target_id is None or item.get("id") == target_id:
                results.append({"category": cat, **item})

    output = {
        "status": "ok",
        "count": len(results),
        "memories": results
    }
    print(json.dumps(output, ensure_ascii=False))
    sys.exit(0)

def action_update(args, ltm_path: str):
    if args.id is None:
        print(json.dumps({"status": "error", "message": "El parámetro --id es obligatorio para update."}, ensure_ascii=False))
        sys.exit(1)
    if not args.content:
        print(json.dumps({"status": "error", "message": "El parámetro --content es obligatorio para update."}, ensure_ascii=False))
        sys.exit(1)

    data = load_data(ltm_path)
    updated = False
    updated_item = None

    for cat in VALID_CATEGORIES:
        for item in data.get(cat, []):
            if item.get("id") == args.id:
                item["content"] = args.content.strip()
                if args.title:
                    item["title"] = args.title.strip()
                updated = True
                updated_item = item
                break
        if updated:
            break

    if not updated:
        print(json.dumps({"status": "error", "message": f"No se encontró ningún recuerdo con ID {args.id}."}, ensure_ascii=False))
        sys.exit(1)

    if save_data(ltm_path, data):
        output = {
            "status": "ok",
            "message": f"Recuerdo con ID {args.id} actualizado exitosamente.",
            "item": updated_item
        }
        print(json.dumps(output, ensure_ascii=False))
        sys.exit(0)
    sys.exit(1)

def action_delete(args, ltm_path: str):
    if args.id is None:
        print(json.dumps({"status": "error", "message": "El parámetro --id es obligatorio para delete."}, ensure_ascii=False))
        sys.exit(1)

    data = load_data(ltm_path)
    deleted = False
    deleted_item = None

    for cat in VALID_CATEGORIES:
        for item in data.get(cat, []):
            if item.get("id") == args.id:
                deleted_item = item
                data[cat].remove(item)
                deleted = True
                break
        if deleted:
            break

    if not deleted:
        print(json.dumps({"status": "error", "message": f"No se encontró ningún recuerdo con ID {args.id}."}, ensure_ascii=False))
        sys.exit(1)

    if save_data(ltm_path, data):
        output = {
            "status": "ok",
            "message": f"Recuerdo con ID {args.id} eliminado exitosamente.",
            "deleted_item": deleted_item
        }
        print(json.dumps(output, ensure_ascii=False))
        sys.exit(0)
    sys.exit(1)

def main():
    parser = argparse.ArgumentParser(description="Gestor determinista de LTM de Akai")
    parser.add_argument("--action", choices=["add", "get", "update", "delete"], required=True)
    parser.add_argument("--category", choices=VALID_CATEGORIES, default=None)
    parser.add_argument("--id", type=int, default=None)
    parser.add_argument("--title", type=str, default=None)
    parser.add_argument("--content", type=str, default=None)

    args = parser.parse_args()
    ltm_path = get_ltm_path()

    if args.action == "add":
        action_add(args, ltm_path)
    elif args.action == "get":
        action_get(args, ltm_path)
    elif args.action == "update":
        action_update(args, ltm_path)
    elif args.action == "delete":
        action_delete(args, ltm_path)

if __name__ == "__main__":
    main()
