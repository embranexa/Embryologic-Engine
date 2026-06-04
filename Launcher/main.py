import sys

from app import App

def main():
    app = App(sys.argv)
    app.connect()

if __name__ == "__main__":
    import os
    os.system('clear')
    main()