GMLoader is a program that can load CSharpScript files and recompile non-YYC GM:Studio games, it uses [UndertaleModLib](https://github.com/UnderminersTeam/UndertaleModTool) as a library to recompile the data.

It will create backup.win at the game root folder and will always recompile from the backup to ensure that you'll never corrupt the data.

# Installation and usage
[Vortex](https://www.nexusmods.com/about/vortex/) or [Mod Organizer 2](https://www.nexusmods.com/skyrimspecialedition/mods/6194) mod managers are supported by GMLoader for some specific games.\
You will only need to run GMLoader **once** everytime your adding or removing mods that requires GMLoader, this will save your time recompiling the data.

### Vortex instruction
You need to ensure that Vortex has supported the game that you want to mod and GMLoader can be installed by Vortex through the manager.\
After installing GMLoader, restart Vortex and run GMLoader from the dashboard below
![image](https://github.com/user-attachments/assets/88bbda29-f187-4ed0-975b-d75c7e633dae)

### Mod Organizer 2 instruction
You need MO2 Plugin for the game that you want to mod and GMLoader itself **must be installed manually** because of VFS issue, the mods that require GMLoader can still be installed with MO2.

After manually installing GMLoader, restart MO2 if you have it open then click the bar with the game's name below (at the right panel)\
![image](https://github.com/user-attachments/assets/f3541267-f6f9-4b9b-bfe6-0347b65f3a41)\
Select GMLoader at the dropdown and press Run.

### Manual installation instruction
Extract GMLoader archive into the game folder then run GMLoader.exe

## Configuration
GMLoader has a configuration file named **GMLoader.ini** that you can edit to change compilation settings, it's best to leave it by default.

# FAQ

How do I extract the GMLoader file
* Use [7zip](https://www.7-zip.org/download.html) or [Nanazip](https://github.com/M2Team/NanaZip)

I got a Game Data Hash mismatch error
* It's usually caused by game update and the hash code of the data needs to be updated, do what it says and wait for the hash code to be updated.

My game crashed
* Copy the crash message then send GMLoader.log that's located at the game folder with the copied crash message to the relevant modding channel.

What games that are currently supported by GMLoader
* [ZERO Sievert](https://www.nexusmods.com/zerosievert/mods/34) - The [Vortex extension](https://www.nexusmods.com/site/mods/618) and [MO2 plugin](https://www.nexusmods.com/site/mods/617) are made by me.
* [Pizza Tower](https://www.nexusmods.com/pizzatower/mods/5) - The [Vortex extension](https://www.nexusmods.com/site/mods/682) and [MO2 plugin](https://www.nexusmods.com/site/mods/683) are made by me.

I want to make mods
* [Modders Guide](https://github.com/Senjay-id/GMLoader/wiki/Modders-guide)