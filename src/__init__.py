def main():
    try:
        from .gui.main_window import MainWindow
        app = MainWindow()
        app.mainloop()
    except ImportError as e:
        print("La interfaz gráfica (GUI) no está disponible porque faltan dependencias (ej. ttkbootstrap/Pillow):", e)
        print("Puedes ejecutar la consola interactiva dual usando: python agendador_dual.py")
