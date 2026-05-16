# SteamGrid Grabber

Native Linux GUI application for browsing and downloading game assets from [SteamGridDB](https://www.steamgriddb.com/). Built with GTK4 and Python.

![Version](https://img.shields.io/badge/version-3.0-blue) ![License](https://img.shields.io/badge/license-MIT-green) ![Platform](https://img.shields.io/badge/platform-Linux-orange)
![](images/screenshot.png)

## Features

- 🎮 **Search & Browse** - Search for any game and browse its SteamGridDB assets
- 🖼️ **Asset Types** - Download Grids, Heroes, Logos, and Icons
- 👁️ **Preview** - Click any thumbnail to view the full-size image
- 🎨 **Customizable Theme** - Light, dark, or system theme with custom accent and background colors
- ⚙️ **Configurable** - Set maximum assets to load for performance
- 📝 **Smart Filenames** - Downloads are automatically named like `GameName_Grids_2026-05-16.png`
- 💾 **Persistent Settings** - All preferences saved between sessions
- 🧵 **Multithreaded** - Background loading keeps the UI responsive

## Requirements

- **Python 3.8+**
- **GTK 4.0+**
- **Pillow** (Python Imaging Library)
- **Requests** (HTTP library)

### System Dependencies

**Ubuntu/Debian:**
```bash
sudo apt install -y python3-gi python3-gi-cairo gir1.2-gtk-4.0 python3-requests python3-pil
```
**Fedora:**
```bash
sudo dnf install -y python3-gobject gtk4 python3-requests python3-pillow
```
**Arch Linux:**
```bash
sudo pacman -S python-gobject gtk4 python-requests python-pillow
```
## Installation
### Quick Install (System Packages)

1.  Install system dependencies (see above)
    
2.  Download `steamgrid_grabber.py`
    
3.  Make it executable: ```chmod +x steamgrid_grabber.py```
4. Run it: ```./steamgrid_grabber.py```
### Virtual Environment Install
```bash
# Clone or download the project
cd steamgrid-grabber

# Install system dependencies first
sudo apt install -y python3-gi python3-gi-cairo gir1.2-gtk-4.0

# Create and activate virtual environment with system packages
python3 -m venv --system-site-packages venv
source venv/bin/activate

# Install Python packages
pip install requests Pillow

# Run the application
python3 steamgrid_grabber.py
```
### Desktop Entry (Optional)
Create ```~/.local/share/applications/steamgrid-grabber.desktop```:
```bash
[Desktop Entry]
Name=SteamGrid Grabber
Comment=Download SteamGridDB game assets
Exec=/path/to/steamgrid_grabber.py
Icon=applications-games
Terminal=false
Type=Application
Categories=Game;Utility;
```
## Getting an API Key

SteamGridDB requires an API key to access their assets:

1.  Create an account at [SteamGridDB](https://www.steamgriddb.com/)
    
2.  Go to [API Preferences](https://www.steamgriddb.com/profile/preferences/api)
    
3.  Click "Generate API Key"
    
4.  Copy your API key
## Usage

### First Run

1.  Launch the application
    
2.  Click the ⚙️ **Settings** button in the top-right corner
    
3.  Paste your SteamGridDB API key in the "API Configuration" section
    
4.  Click **Save Settings**
    

### Searching for Games

1.  Type a game name in the search bar (e.g., "Celeste", "Half-Life")
    
2.  Press **Enter** or click **Search**
    
3.  Select a game from the results list on the left
    
4.  Assets will automatically load on the right
    

### Browsing Assets

-   Use the **Type** buttons (Grids, Heroes, Logos, Icons) to switch between asset categories
    
-   **Click** any thumbnail to preview the full-size image
    
-   **Click Download** on any asset card to save it to your computer
    
-   Files are saved with clean names like `Celeste_Grids_2026-05-16.png`
    

### Customizing the App

Click the ⚙️ **Settings** button to access:

-   **API Configuration** - Manage your SteamGridDB API key
    
-   **Asset Settings** - Set maximum assets to load (10-200, default: 40)
    
-   **Appearance**:
    
    -   **Theme** - System, Light, or Dark mode
        
    -   **Accent Color** - Choose from presets or use the color picker
        
    -   **Background Color** - Custom background with color picker
        
    -   **Reset buttons** - Return to defaults
        

All settings are saved automatically to```~/.config/steamgrid-grabber/config.json```.
## Configuration

Settings are stored in```~/.config/steamgrid-grabber/config.json```:
```json
{
  "api_key": "your_api_key_here",
  "theme": "system",
  "accent_color": "#3584e4",
  "background_color": "@window_bg_color",
  "max_assets": 40
}
```
You can edit this file manually if needed.
## Tips

-   **Performance**: Lower the "Maximum assets" setting (20-50) for faster loading on slower connections
    
-   **File Organization**: Downloaded files are named with the game name, asset type, and date for easy sorting
    
-   **Color Customization**: Use the color picker for any custom color, or click a preset for quick changes
    
-   **API Key Security**: Your API key is stored locally in `~/.config/steamgrid-grabber/` and never shared
    

## Troubleshooting

**"Please configure your API key in Settings"**

-   Make sure you've entered and saved your API key in the Settings dialog
    
-   Verify the API key is valid at [SteamGridDB API Preferences](https://www.steamgriddb.com/profile/preferences/api)
    

**No assets showing**

-   Some games may have limited assets for certain types
    
-   Try switching between Grids, Heroes, Logos, and Icons
    
-   Ensure your API key is valid
    

**Application won't start**

-   Verify GTK4 is installed:```pkg-config --modversion gtk4```
-   Check Python dependencies: `-c "import gi; gi.require_version('Gtk', '4.0')"`
## License

This project is licensed under the MIT License - see the [LICENSE](https://license/) file for details.

## Acknowledgments

-   [SteamGridDB](https://www.steamgriddb.com/) for their amazing asset database and API
    
-   GTK and GNOME teams for the excellent UI toolkit
    
-   All contributors and users
    

----------

**Note**: This application is not affiliated with SteamGridDB. Please respect their [API terms of service](https://www.steamgriddb.com/api/v2) when using this application.
