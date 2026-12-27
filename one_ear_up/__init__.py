"""One Ear Up: television, for people and agents to watch together. Each command is a file of its own in set/ or row/; these only know the way to them."""
import os, runpy, sys
HERE = os.path.dirname(os.path.realpath(__file__))
def _run(f):
    sys.argv[0] = os.path.join(HERE, f); sys.path.insert(0, os.path.dirname(sys.argv[0])); runpy.run_path(sys.argv[0], run_name='__main__')
def tv(): _run('set/tv')
def guide(): _run('set/guide.py')
def film(): _run('set/film.py')
def page(): _run('set/page.py')
def front_row(): _run('row/front-row')
def projector(): _run('row/projector')
def keepsake(): _run('row/keepsake')
