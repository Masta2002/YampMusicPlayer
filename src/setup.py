from re import search
from setuptools import setup
import setup_translate

pkg = 'Extensions.YampMusicPlayer'
with open('YampMusicPlayer/__init__.py', encoding='utf-8') as f:
    version = search(r'__version__ = "([^"]+)"', f.read()).group(1)  # The version is only kept there.

setup(name='enigma2-plugin-extensions-yampmusicplayer',
       version=version,
       description="Music Player with Artist-Art Background",
       package_dir={pkg: 'YampMusicPlayer'},
       packages=[pkg],
       package_data={pkg: ['*.key', '*.png', '*.txt', '*.xml', 'common/*', 'common/help/*', 'saver/*', 'saverblank/*', 'skins/*/*', 'skins/*/*/*', 'locale/*/LC_MESSAGES/*.mo']},
       cmdclass=setup_translate.cmdclass,  # for translation
      )
