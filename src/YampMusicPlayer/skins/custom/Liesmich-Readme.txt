Eigene Skins / Own skins
------------------------

Dieses Verzeichnis ist fuer einen eigenen Skin gedacht.

1. Die XML-Dateien, die geaendert werden sollen, aus skins/fhd (Standard) oder skins/fhdCoffee hierher kopieren.
   Yamp.xml muss dabei sein: Nur dann steht der Skin nach einem GUI-Neustart in den Einstellungen zur Auswahl.
   Alles, was hier fehlt (XML-Dateien fuer andere Bildschirme), nimmt Yamp aus dem Standard-Skin.
2. Bilder im Skin mit vollem Pfad angeben. Die Bilder des Standard-Skins liegen in skins/fhd.
3. Yamp hat nur noch einen Skin fuer HD, FHD und WQHD. Alle Masse stehen im Raster 1920x1080, Enigma2 rechnet sie um:
     <screen name="YampScreenV33" resolution="1920,1080" ...>
   Fehlt "resolution", ergaenzt Yamp es selbst: 1280,720 in skins/custom, 1920,1080 in skins/fhdCustom.
   Linien mindestens 2 Pixel dick machen, Zeilenhoehen durch 3 teilbar waehlen (39, 42, 45). Sonst verschwinden
   Linien in HD oder Streifen passen nicht mehr zu den Zeilen.
4. Eigene Attribute der Listen (itemPos, itemSize, itemFont0, itemSizeLine1, iconFilePos ...) werden genauso umgerechnet.
5. Anbieter der Cover und Liedtexte: prov_deezer.png und prov_lrclib.png ersetzen prov_google.png und prov_chartlyrics.png.
   Alte Pfade (skins/default, skins/defaultTV, die alten Bilder) leitet Yamp um.
6. Ist der Skin an diese Version angepasst, hier eine leere Datei V<Version>.ver anlegen, zum Beispiel V3.3.5.ver.
   Dann kommt der Hinweis auf einen alten Skin nicht mehr.

Startet Yamp nach einer Aenderung nicht mehr, Yamp.xml umbenennen oder loeschen und die GUI neu starten.
Danach laeuft Yamp wieder mit dem Standard-Skin.

------------------------

This folder is for your own skin.

1. Copy the XML files that you want to change from skins/fhd (standard) or skins/fhdCoffee to this folder.
   Yamp.xml is needed: only then the skin can be selected in the settings, after a restart of the GUI.
   Yamp takes everything that is missing here (XML files of other screens) from the standard skin.
2. Use full paths for the pictures. The pictures of the standard skin are in skins/fhd.
3. Yamp has only one skin for HD, FHD and WQHD now. All sizes use the grid 1920x1080, Enigma2 converts them:
     <screen name="YampScreenV33" resolution="1920,1080" ...>
   If "resolution" is missing, Yamp adds it: 1280,720 in skins/custom, 1920,1080 in skins/fhdCustom.
   Lines need at least 2 pixels and item heights should be divisible by 3 (39, 42, 45). Otherwise lines disappear
   in HD or the stripes do not match the lines of the list.
4. The own attributes of the lists (itemPos, itemSize, itemFont0, itemSizeLine1, iconFilePos ...) are converted as well.
5. Providers of covers and lyrics: prov_deezer.png and prov_lrclib.png replace prov_google.png and prov_chartlyrics.png.
   Yamp redirects old paths (skins/default, skins/defaultTV, the old pictures).
6. When the skin matches this version, create an empty file V<version>.ver here, for example V3.3.5.ver.
   Then the message about an old skin is not shown any more.

If Yamp does not start after a change, rename or delete Yamp.xml and restart the GUI.
Yamp uses the standard skin again then.
