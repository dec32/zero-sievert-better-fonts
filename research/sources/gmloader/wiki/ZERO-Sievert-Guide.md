This guide assumes that your familiar with [UndertaleModTool](https://github.com/UnderminersTeam/UndertaleModTool) and [GMLoader](https://github.com/Senjay-id/GMLoader/wiki/Modders-guide)

## Requirement
[GMLoader](https://www.nexusmods.com/zerosievert/mods/34) from nexus, the one from modders guide is not valid.\
[GIMP](https://www.gimp.org/) or [Aseprite](https://www.aseprite.org/) or other image editor\
[Visual Studio Code](https://code.visualstudio.com/) with [Stitch](https://marketplace.visualstudio.com/items?itemName=bscotch.bscotch-stitch-vscode) or other text editor\
[7-Zip](https://www.7-zip.org/) or [Nanazip](https://github.com/M2Team/NanaZip) or other file archiver

## Where the data is stored
You can find references to the item's properties at **ZERO Sievert\\ZS_vanilla\\gamedata**\
You may make edits to the files to change their values but it isn't recommended because game update will invalidate these files.
[Json Override Framework](https://www.nexusmods.com/zerosievert/mods/46) or [LazyDataLib](https://www.nexusmods.com/zerosievert/mods/96) can help alleviate the issue.

## Adding items into the game
The [Modders guide](https://github.com/Senjay-id/GMLoader/wiki/Modders-guide) should already explained how you can replace any texture files inside the game data so we're gonna try adding a new item into the game.\
Try making one using any image editor mentioned above, then name it **mysprite.png** then place it at\
**ZERO Sievert\\mods\\textures**

Make a text file named **myspriteproperties.yaml** place it at **ZERO Sievert\\mods\\config\\textures_properties\\**  
then write this
```yaml
mysprite: 
  frames: 1
  x: 0
  y: 0
```

For the next part we'll need to use [LazyDataLib](https://www.nexusmods.com/zerosievert/mods/96) to import the data into the game. Install it by just extracting the mod files into the game folder.

Make a new text file named **gml_Object_obj_cursor_Create_0.gml** place the file into\
**ZERO Sievert\\mods\\code\\appendgml\\mymodname\\**\
Open the file using [Visual Studio Code](https://code.visualstudio.com/) or other text editor and copy paste the code below
```gml
// Initialize the item's data as a tradeable and consumable item
item_set("my_item_id", "basic", "categoria", "consumable");
item_set("my_item_id", "basic", "description", "my first modded item");
item_set("my_item_id", "basic", "name", "my modded item");
item_set("my_item_id", "basic", "quest_item", false);
item_set("my_item_id", "basic", "can_be_sold", true);
item_set("my_item_id", "basic", "scrap", "none");
item_set("my_item_id", "basic", "sprite_ingame", "mysprite");
item_set("my_item_id", "basic", "sprite_inv", "mysprite");
item_set("my_item_id", "basic", "stack_max", 1);
item_set("my_item_id", "basic", "value", 100);
item_set("my_item_id", "basic", "weight", 1);

item_set("my_item_id", "consumable", "animation", "s_arms_eat");
item_set("my_item_id", "consumable", "energy", 10);
item_set("my_item_id", "consumable", "fatigue", 0);
item_set("my_item_id", "consumable", "radiation", 0);
item_set("my_item_id", "consumable", "sound", "snd_eating_1");
item_set("my_item_id", "consumable", "thirst", 10);

// Add the item into the first trader with 100% chance, requires 0 reputation level and at 1 quantity
trader_set("bar", "items", 100, "my_item_id", 0, 1);
```
Then save the file and run GMLoader, you should see your item at the trader's menu now.

## Adding audio files into the data
[External Audio Framework](https://www.nexusmods.com/zerosievert/mods/35) is needed for this. Install it by extracting into the game folder

The accepted audio format is **.ogg** or **.wav**\
You should only use **ogg** format for music or long audio track and **wav** format for repeating audio files like gunshot or footstep.\
Place the audio file that you want to load at **ZERO Sievert\\mods\\sounds**

if your audio name is **my_eating_sound.ogg** you can reference your audio by the filename without the extension, for example
```gml
item_set("my_item_id", "consumable", "sound", "my_eating_sound");
```

## Script references
as of 1.2.47
```
gml_GlobalScript___building_system:    // starts the game
gml_GlobalScript___uiInit:             // start the game UI
gml_GlobalScript___uiInitEnvironment:  // next to start
gml_Object_obj_logo_screen_Create_0:   // game start
gml_Object_obj_logo_screen_Step_0:     // game loading screen
gml_Object_obj_gamepad_Create_0:       // during logo_screen_Steps
gml_Object_obj_cursor_Create_0:        // during logo_screen_Steps
gml_Object_obj_main_menu_Create_0:     // 
gml_Object_obj_main_menu_Step_0:       //
gml_Object_obj_controller_Create_0:    // hub/map start to load
gml_Object_obj_player_Step_0:          // every tick (in hub or raid)
gml_Object_obj_map_generator_Create_0: // map generating start before raid
gml_Object_obj_map_generator_Step_0:   // map generating tick  before raid
gml_Object_obj_train_Step_0:           // train animation
gml_Object_obj_exit_screen_Create_0:   // end of raid
gml_Object_obj_exit_screen_Step_0:     // every tick at end of raid screen
//... exit events
gml_Object_obj_player_CleanUp_0:       //
gml_Object_obj_player_Destroy_0:       //
```