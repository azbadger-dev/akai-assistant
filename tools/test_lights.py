#!/usr/bin/env python3
"""
tools/test_lights.py — Utilidad de verificación y control local para luces Magic Home / FluxLED.
Permite probar conectividad, encendido, colores y escenas directamente en la red local.
"""
import argparse
import os
import sys

# Forzar codificación UTF-8 segura en Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# Agregar src/akai_brain al path
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), "src", "akai_brain"))

from magichome_mcp.controller import MagicHomeController
from magichome_mcp.scenes import ScenesManager


def print_header(ctrl: MagicHomeController | None = None):
    print("=" * 65)
    print("  AKAI OS ASSISTANT — CONTROL DE ILUMINACIÓN MAGIC HOME / FLUXLED")
    if ctrl and ctrl.devices:
        devs = " | ".join(
            f"{conf.get('name', k)} ({conf.get('ip', '?')})" for k, conf in ctrl.devices.items()
        )
        print(f"  Endpoints: {devs} : 5577")
    else:
        print("  Endpoints: configurados en src/akai_brain/lighting_devices.json : 5577")
    print("=" * 65)


def show_status(ctrl: MagicHomeController):
    print("\n🔍 Consultando estado en tiempo real...")
    res = ctrl.get_status("all")
    statuses = res.get("statuses", {})
    for dev_key, st in statuses.items():
        name = st.get("name", dev_key).capitalize()
        ip = st.get("ip")
        online = "ONLINE" if st.get("online") else "OFFLINE"
        power = "ON" if st.get("is_on") else "OFF"
        rgb = st.get("rgb", [0, 0, 0])
        warm = st.get("warm_white", 0)
        mode = st.get("color_mode", "N/A")
        print(f"  • {name:<10} [{ip}] : {online} | Power: {power:<3} | RGB: {rgb} | Blanco Cálido: {warm} | Modo: {mode}")
    print()


def interactive_menu():
    ctrl = MagicHomeController()
    mgr = ScenesManager()

    while True:
        print_header(ctrl)
        print("  1. Consultar estado de las luces")
        print("  2. Encender todas las luces")
        print("  3. Apagar todas las luces")
        print("  4. Activar 'Modo normal' (Monitor Rojo, Cama Salmón)")
        print("  5. Activar 'Modo Akai' (Ambas en Carmesí)")
        print("  6. Activar 'Modo cálido' (Diodos blancos nativos: 15% monitor, 30% cama)")
        print("  7. Activar 'Modo 2022' (Monitor Azul, Cama Rojo)")
        print("  8. Alternar luz individual (Monitor o Cama)")
        print("  0. Salir")
        print("-" * 65)

        try:
            choice = input("Selecciona una opción [0-8]: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nSaliendo...")
            break

        if choice == "0":
            print("¡Hasta luego!")
            break
        elif choice == "1":
            show_status(ctrl)
        elif choice == "2":
            print("Encendiendo todas las luces...")
            res = ctrl.set_power("all", True)
            print("Resultado:", res.get("success"))
        elif choice == "3":
            print("Apagando todas las luces...")
            res = ctrl.set_power("all", False)
            print("Resultado:", res.get("success"))
        elif choice == "4":
            print("Aplicando 'Modo normal'...")
            res = mgr.apply_scene("modo_normal", ctrl)
            print("Resultado:", res.get("success"))
        elif choice == "5":
            print("Aplicando 'Modo Akai'...")
            res = mgr.apply_scene("modo_akai", ctrl)
            print("Resultado:", res.get("success"))
        elif choice == "6":
            print("Aplicando 'Modo cálido'...")
            res = mgr.apply_scene("modo_calido", ctrl)
            print("Resultado:", res.get("success"))
        elif choice == "7":
            print("Aplicando 'Modo 2022'...")
            res = mgr.apply_scene("modo_2022", ctrl)
            print("Resultado:", res.get("success"))
        elif choice == "8":
            target = input("¿Qué luz? ('monitor' o 'cama'): ").strip().lower()
            action = input("¿Acción? ('on', 'off', 'warm', 'color'): ").strip().lower()
            if action == "on":
                ctrl.set_power(target, True)
            elif action == "off":
                ctrl.set_power(target, False)
            elif action == "warm":
                lvl = int(input("Nivel de blanco cálido (0-100): ").strip() or "50")
                ctrl.set_warm_white(target, lvl)
            elif action == "color":
                hex_c = input("Color Hex (ej. #FF0000): ").strip()
                ctrl.set_color(target, color_hex=hex_c)
        else:
            print("Opción inválida.")

        input("\nPresiona Enter para continuar...")


def main():
    parser = argparse.ArgumentParser(description="Test local lights via Magic Home / FluxLED")
    parser.add_argument("--status", action="store_true", help="Muestra estado actual")
    parser.add_argument("--device", type=str, default="all", help="Dispositivo objetivo ('monitor', 'cama' o 'all') [predeterminado: 'all']")
    parser.add_argument("--on", action="store_true", help="Enciende el dispositivo o todas las luces")
    parser.add_argument("--off", action="store_true", help="Apaga el dispositivo o todas las luces")
    parser.add_argument("--color", type=str, help="Establece color HEX (ej. #FF0000) o RGB (ej. 255,0,0)")
    parser.add_argument("--warm", type=int, help="Establece nivel de blanco cálido (0-100)")
    parser.add_argument("--brightness", type=int, help="Establece nivel de brillo (0-100)")
    parser.add_argument("--scene", type=str, help="Aplica una escena (ej. modo_normal, modo_akai, modo_calido, modo_2022)")
    args = parser.parse_args()

    ctrl = MagicHomeController()
    mgr = ScenesManager()

    if args.status:
        show_status(ctrl)
    elif args.on:
        print(f"Encendiendo '{args.device}'...")
        print(ctrl.set_power(args.device, True))
    elif args.off:
        print(f"Apagando '{args.device}'...")
        print(ctrl.set_power(args.device, False))
    elif args.color:
        raw_c = args.color.strip()
        if "," in raw_c:
            rgb = [int(x.strip()) for x in raw_c.split(",")]
            print(f"Estableciendo color RGB {rgb} en '{args.device}'...")
            print(ctrl.set_color(args.device, rgb=rgb))
        else:
            print(f"Estableciendo color HEX {raw_c} en '{args.device}'...")
            print(ctrl.set_color(args.device, color_hex=raw_c))
    elif args.warm is not None:
        print(f"Estableciendo blanco cálido al {args.warm}% en '{args.device}'...")
        print(ctrl.set_warm_white(args.device, args.warm))
    elif args.brightness is not None:
        print(f"Estableciendo brillo al {args.brightness}% en '{args.device}'...")
        print(ctrl.set_brightness(args.device, args.brightness))
    elif args.scene:
        print(f"Aplicando escena '{args.scene}'...")
        print(mgr.apply_scene(args.scene, ctrl))
    else:
        interactive_menu()


if __name__ == "__main__":
    main()
