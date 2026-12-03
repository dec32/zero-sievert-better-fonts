## Requirement

* File archiver software, I recommend [7zip](https://www.7-zip.org/download.html) or [Nanazip](https://github.com/M2Team/NanaZip).

* Any text editor software, the guide will use [Visual Studio Code](https://code.visualstudio.com/), I recommend to also get [Stitch](https://marketplace.visualstudio.com/items?itemName=bscotch.bscotch-stitch-vscode) for VSC

* [UndertaleModTool](https://github.com/UnderminersTeam/UndertaleModTool/releases)\
Pick the one labeled with "Latest" and click the highlighted file\
![image](https://github.com/user-attachments/assets/92a33e44-43b1-4c84-96e0-51a4130c9ec0)\
Extract using the mentioned file archiver to anywhere, I recommend C:\Modding\Tools\UndertaleModTool

* [Test.Project.zip](https://github.com/user-attachments/files/17081798/Test.Project.zip) - We'll be using this test game to mod it, extract anywhere.

* [GMLoader](https://drive.google.com/file/d/1m5Y2FfZvdx8lGyuEKWzU72Ju12wKS4Z5/view?usp=sharing) - This build of GMLoader is tuned for the Test Project, extract to where you've extracted the Test Project. It should look like this\
![image](https://github.com/user-attachments/assets/945d0fda-2688-4cbb-894d-71285a775e21)

## Getting started
In the test project, right click data.win and choose "open with" then "Choose another app" make sure that "Always use this app to open .win files" is ticked.\
Click "More apps" scroll down to the bottom and click "Look for another app on this PC"\
Navigate to where you've extracted the **UndertaleModTool** click UndertaleModTool.exe then Open.

Now you can open any data.win with ease\
![image](https://github.com/user-attachments/assets/8d6e007f-78e0-4a43-9fca-6b26f0c76b9a)

## Patching the code
After opening the data.win click the Game objects and choose obj_player then click the triple dot\
![image](https://github.com/user-attachments/assets/62d293e0-c4c1-40b3-9fa7-32b701d0bc5e)

Now we have this\
![image](https://github.com/user-attachments/assets/6cf43a44-9393-4076-bd21-2b6a571a2565)

Let's try changing the max hp of the player to 125\
Minimize UndertaleModTool and navigate to the Test Project folder, open the mods folder\
Create a new file based on the name of the code which is **gml_Object_obj_player_Create_0.gml**\
![image](https://github.com/user-attachments/assets/eda3df1e-e508-4ff6-b3d5-89065a41e3e9)\
Open the file with any text editor mentioned above, head back to UndertaleModTool, copy the content of the code and paste to the file\
![image](https://github.com/user-attachments/assets/74bd980f-72f5-4a53-9401-1c5ff9dc0ff7)\
Edit the **maxHP = 100** into **maxHP = 125** then press **Ctrl + S** to save the file.

Close UndertaleModTool, if it asks if you want to save changes then press no. head over to the Test Project folder and then run **GMLoader.exe** to patch the game

If you see the max hp has changed to 125 then congrats, you've patched the game's code.\
![image](https://github.com/user-attachments/assets/fb450b5c-ebc9-460a-9b09-1d7b4dd0438e)

## Adding or modifying sprites
You can read the [ImportTexture](https://github.com/Senjay-id/GMLoader/wiki/Modders-guide#importtexture-built-in) script below for a brief explanation.

## Advanced C# scripting
GMLoader allows you to load CSharpScript files in which the file extension is ".csx"\
You can load it before the builtin scripts at mods\csx\pre\
Or you can load it after the builtin scripts at mods\csx\post\
Or you can even load it after patching the data at mods\csx\after (Useful for sanity checking)

Whether to load it before or after the builtin scripts depends on your needs.\
Below are builtin scripts included by GMLoader, they are loaded in alphabetical order.

### ImportTexture (built-in)
Allows you to import sprite assets at mods\textures or tilesets(background) sprites at mods\textures\backgrounds\
If a sprite doesn't exists in the data, it will create a new sprite asset to the data, otherwise it will modify existing sprites.

**Sprites**\
Sprites will use the strip style format, refer to [here](https://manual.gamemaker.io/monthly/en/The_Asset_Editors/Sprite_Properties/Sprite_Strips.htm).

If you want to change the property of the sprite, you need to create a sprite configuration file named **anyname.yaml** at mods\config\textures_properties\
then you can set the sprite properties like this
```yaml
# It can be something as simple as this
my_cool_sprite_name:
  frames: 1

# Or as complete as this one
my_other_sprite_name:
  frames: 1
  x: 0
  y: 0
  transparent: false
  smooth: false
  preload: false
  bounding_box_type: 0
  bbox_left: 0
  bbox_right: 0
  bbox_top: 0
  bbox_bottom: 0
  sepmasks: 0
  speed_type: 0
  frame_speed: 0.15

# If you don't set a property then the default value will be used from GMLoader.ini
```
**Tileset or background sprites**\
If you want to change the property of the background sprite, you need to create a sprite configuration file named **anyname.yaml** at mods\config\textures_properties\backgrounds
then you can set the sprite properties like this
```yaml
tile_test:
  tile_count: 1
  tile_width: 16
  tile_height: 16
  border_x: 2
  border_y: 2
  tile_column: 3
  item_per_tile: 1
  transparent: false
  smooth: false
  preload: false
  frametime: 66666

# If you don't set a property then the default value will be used from GMLoader.ini
```

### ImportShader
Allows you to import any exported shader files at mods\shader\any shader folder name

### NewObjectManipulation
Allows you add a new object and manipulate their properties in form of json files.\
The filename will be used as the object name (without .json)\
You can use this config below as a template
```json
{
    "Sprite": "s_playersprite",
    "Parent": "obj_controller",
    "TextureMaskID": "s_hitbox_player",
    "CollisionShape": "Box",
    "IsVisible": true,
    "IsSolid": false,
    "IsPersistent": false,
    "UsesPhysics": false,
    "IsSensor": false
}
```
Put the configuration files at mods\config\new_object

### ImportGML
Allows you to import .gml files and completely replacing the code from mods\code

### ~~AppendGML~~ Legacy, please use ImportConfigDefinedCode instead
Allows you to append gml codes to any existing gml files instead of entirely replacing them.\
You need to put the GML files at mods\code\appendgml\mycode.gml)

### ~~PrependGML~~ Legacy, please use ImportConfigDefinedCode instead
Allows you to prepend gml codes to any existing gml files instead of entirely replacing them.\
You need to put the GML files at mods\code\prependgml\mycode.gml)

### ImportConfigDefinedCode (built-in)
Allows you to patch gml code files using yaml configuration files at mods\config\code_patch\mypatch.yaml\
Available patching methods to choose are findreplace, findreplacetrim, findprepend, findappend, findprependtrim, findappendtrim findreplaceregex, prepend, append.

**findreplace**\
Find an existing code content as string, replace the string. use this if the find string is single line.

**findreplacetrim**\
Find an existing code content as string and trim the whitespace then replace the string, use this if the find string is multiple lines

**findprepend or findappend**\
Find an existing code content as string, prepend or append any string in a newline above/below

**findprependtrim or findappendtrim**\
Find an existing code content as string and trim the whitespace, prepend or append any string in a newline above/below

**findreplaceregex**\
Find an existing code content as string using regex

**prepend or append**\
Prepend or append a code string into an existing code

```yaml
gml_GlobalScript_something:
  - type: findreplace 
  
    find: |-
        something = false;
    code: |-
        something = true;

  - type: findreplacetrim

    find: |-
        {
            var player_hp = 100;
            var player_level = 10;
        }
    code: |-
        {
            var player_hp = 10000;
            var player_level = 999;
        }

gml_Object_obj_player_Create_0:
  - type: prepend

    code: |-
        global.player_alive = true;

  - type: append

    code: |-
        global.player_flying = true;
```

### ExistingObjectManipulation
Same as the NewObjectManipulation but instead of adding a new object, it will manipulate existing object.
You need to put the configuration files at mods\config\existing_object

### ImportRoom
Allows you to import any exported room files at mods\room\anyroomname.json\
In order to export the room files, you need to copy the file from **mods\csx\builtin\exportscript\exportRoom.csx** into **mods\csx\post**

Then run GMLoader, room files will be exported to GameFolder\Export\Exported_Rooms\
This makes sure that you will export the room after all modification changes has been applied.

## LEGACY documentation
### ImportTexture (**LEGACY**)
Allows you to import sprite assets at mods\textures or tilesets(background) sprites at mods\textures\backgrounds\
If a sprite doesn't exists in the data, it will create a new sprite asset to the data, otherwise it will modify existing sprites.

**Sprites**\
Sprites that has more than one frame will need to be converted to a strip format, refer to [here](https://manual.gamemaker.io/monthly/en/The_Asset_Editors/Sprite_Properties/Sprite_Strips.htm).

A minimum naming convention of spriteName_f1.png is required for sprite assets, then you can add other suffixes to modify the sprite properties. The suffixes for sprite are\
_f = the number of frames that the sprite has\
_x = the origin position of x from the sprite\
_y = the origin position of y from the sprite\
_st = the speed type of the sprite, 0 for framespersecond || 1 for framespergameframe ([More information](https://manual.gamemaker.io/beta/en/GameMaker_Language/GML_Reference/Asset_Management/Sprites/Sprite_Manipulation/sprite_set_speed.htm))\
_s = the speed of how much a sprite animation plays, has no effect for sprite that only has 1 frame\
_b = the bounding box type of the sprite, 0 for automatic || 1 for fullimage || 2 for manual ([More information](https://manual.gamemaker.io/beta/en/GameMaker_Language/GML_Reference/Asset_Management/Sprites/Sprite_Manipulation/sprite_set_bbox_mode.htm))\
_left = the left side collision box of the sprite, has no effect if the bounding box type is not manual ([More information](https://manual.gamemaker.io/beta/en/GameMaker_Language/GML_Reference/Asset_Management/Sprites/Sprite_Manipulation/sprite_set_bbox.htm))\
_right = same as above but right\
_bot = same as above but bottom\
_top = same as above but top

You can set the suffixes after _f in any order!\
spriteName_f1_x6_y9 <== This is valid\
spriteName_f5_b0_y5_x10 <== This is valid\
spriteName_b1_x25_y50_f2 <== This is not valid\
x6_spritename_y15_f1 <== This is not valid

**Tilesets sprites**\
A minimum naming convention of spriteName_tc1.png is required for sprite assets, then you can add other suffixes to modify the sprite properties.\
The suffixes for background sprite are\
_tc = the tilecount of the sprite\
_tw = the tile width of the sprite\
_th = the tile height of the sprite\
_x = the x output border of the sprite\
_y = same as above but y\
_col = the tile column of the sprite\
_ipt = the number of item per tile

You can set the suffixes after _tc in any order!\
spriteName_tc12_tw16_th32 <== This is valid\
spriteName_tc5_x5_y5_col3 <== This is valid\
spriteName_col5_x25_y50_tc24 <== This is not valid\
x6_spritename_y15_tc2 <== This is not valid

If you don't set certain suffixes they will be defaulted to the config file.

## Adding or modifying sprites (**LEGACY**)
You can read the [ImportSprite](https://github.com/Senjay-id/GMLoader/wiki/Modders-guide#importtexture) script below for a brief explanation.\
Open the data.win and click the sprites tab then click spr_something to inspect the sprite and their properties.

Minimize UndertaleModTool and navigate to the test project folder.\
Rename the sprite.png file into spr_something.png then copy to the mods\textures\
Close UndertaleModTool and run GMLoader.exe to patch the sprite. The red square should now be changed into a player sprite.\
![image](https://github.com/user-attachments/assets/ac27b248-5972-4f5c-98ef-1890205f82c2)