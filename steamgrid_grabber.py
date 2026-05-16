#!/usr/bin/env python3
"""
SteamGrid Grabber - A modern Linux GUI application for downloading SteamGridDB assets
"""

import gi
gi.require_version('Gtk', '4.0')
from gi.repository import Gtk, GLib, Gdk, Gio, Pango
import requests
import threading
import os
from pathlib import Path
from io import BytesIO
from PIL import Image
import json
import re
from datetime import datetime
from urllib.parse import urlparse

class SteamGridAPI:
    """Handles all SteamGridDB API interactions"""
    
    BASE_URL = "https://www.steamgriddb.com/api/v2"
    
    def __init__(self, api_key):
        self.api_key = api_key
        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {api_key}",
            "User-Agent": "SteamGrid-Grabber/3.0",
            "Accept": "application/json"
        })
    
    def search_games(self, query):
        """Search for games by name"""
        try:
            response = self.session.get(
                f"{self.BASE_URL}/search/autocomplete/{query}"
            )
            response.raise_for_status()
            data = response.json()
            return data.get('data', [])
        except Exception as e:
            print(f"Search error: {e}")
            return []
    
    def get_assets(self, game_id, asset_type='grids', limit=50):
        """Get assets for a specific game"""
        valid_types = ['grids', 'heroes', 'logos', 'icons']
        if asset_type not in valid_types:
            raise ValueError(f"Invalid asset type: {asset_type}")
        
        try:
            response = self.session.get(
                f"{self.BASE_URL}/{asset_type}/game/{game_id}",
                params={'limit': limit}
            )
            response.raise_for_status()
            data = response.json()
            return data.get('data', [])
        except Exception as e:
            print(f"Asset fetch error: {e}")
            return []
    
    def download_image(self, url):
        """Download an image from URL with proper authentication"""
        try:
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "User-Agent": "SteamGrid-Grabber/3.0"
            }
            
            response = requests.get(url, headers=headers, timeout=30)
            
            if response.status_code == 401:
                response = requests.get(url, timeout=30)
            
            response.raise_for_status()
            return response.content
        except Exception as e:
            print(f"Download error for {url}: {e}")
            return None

class GameCard(Gtk.ListBoxRow):
    """A modern game search result card"""
    
    def __init__(self, game_data):
        super().__init__()
        self.game_data = game_data
        self.set_css_classes(["game-card"])
        
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        
        avatar = Gtk.Image.new_from_icon_name("applications-games-symbolic")
        avatar.set_pixel_size(32)
        avatar.set_margin_end(8)
        box.append(avatar)
        
        info_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        info_box.set_hexpand(True)
        
        name_label = Gtk.Label(label=game_data['name'])
        name_label.set_halign(Gtk.Align.START)
        name_label.set_hexpand(True)
        name_label.set_ellipsize(Pango.EllipsizeMode.END)
        name_label.set_css_classes(["title-4"])
        info_box.append(name_label)
        
        if 'release_date' in game_data and game_data['release_date']:
            date_label = Gtk.Label(label=f"Released: {game_data['release_date']}")
            date_label.set_halign(Gtk.Align.START)
            date_label.set_css_classes(["dim-label", "caption"])
            info_box.append(date_label)
        
        box.append(info_box)
        
        arrow = Gtk.Image.new_from_icon_name("go-next-symbolic")
        box.append(arrow)
        
        self.set_child(box)

class AssetCard(Gtk.Box):
    """A modern card for displaying assets"""
    
    def __init__(self, asset, window, game_name=""):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.asset = asset
        self.window = window
        self.game_name = game_name
        self.set_css_classes(["card"])
        self.set_overflow(Gtk.Overflow.HIDDEN)
        
        image_overlay = Gtk.Overlay()
        image_overlay.set_size_request(200, 200)
        
        self.image_btn = Gtk.Button()
        self.image_btn.set_css_classes(["flat"])
        self.image_btn.set_halign(Gtk.Align.FILL)
        self.image_btn.set_valign(Gtk.Align.FILL)
        self.image_btn.connect('clicked', self.on_image_clicked)
        
        self.image = Gtk.Picture()
        self.image.set_can_shrink(True)
        self.image.set_content_fit(Gtk.ContentFit.COVER)
        self.image.set_size_request(200, 200)
        self.image.set_halign(Gtk.Align.FILL)
        self.image.set_valign(Gtk.Align.FILL)
        self.image_btn.set_child(self.image)
        
        image_overlay.set_child(self.image_btn)
        
        self.spinner = Gtk.Spinner()
        self.spinner.set_size_request(32, 32)
        self.spinner.start()
        self.spinner.set_halign(Gtk.Align.CENTER)
        self.spinner.set_valign(Gtk.Align.CENTER)
        image_overlay.add_overlay(self.spinner)
        
        self.append(image_overlay)
        
        # Info section
        info_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        info_box.set_margin_start(12)
        info_box.set_margin_end(12)
        info_box.set_margin_top(8)
        info_box.set_margin_bottom(4)
        
        width = asset.get('width', '?')
        height = asset.get('height', '?')
        style = asset.get('style', 'default').title()
        
        dim_label = Gtk.Label(label=f"📐 {width}×{height} • {style}")
        dim_label.set_halign(Gtk.Align.START)
        dim_label.set_css_classes(["dim-label", "caption"])
        dim_label.set_ellipsize(Pango.EllipsizeMode.END)
        info_box.append(dim_label)
        
        if 'author' in asset and asset['author']:
            author_name = self.clean_author_name(asset['author'])
            author_label = Gtk.Label(label=f"👤 {author_name}")
            author_label.set_halign(Gtk.Align.START)
            author_label.set_css_classes(["dim-label", "caption"])
            author_label.set_ellipsize(Pango.EllipsizeMode.END)
            info_box.append(author_label)
        
        self.append(info_box)
        
        download_btn = Gtk.Button(label="Download")
        download_btn.set_css_classes(["pill", "suggested-action"])
        download_btn.set_halign(Gtk.Align.FILL)
        download_btn.set_margin_start(12)
        download_btn.set_margin_end(12)
        download_btn.set_margin_bottom(12)
        download_btn.connect('clicked', self.on_download_clicked)
        self.append(download_btn)
    
    def clean_author_name(self, author_data):
        """Clean up author name from SteamGridDB format"""
        if isinstance(author_data, str):
            if author_data.isdigit() and len(author_data) > 10:
                return "Steam User"
            if re.match(r'^[a-f0-9]{17,}$', author_data):
                return "Steam User"
            return author_data
        
        if isinstance(author_data, dict):
            for key in ['name', 'username', 'display_name', 'nickname']:
                if key in author_data and author_data[key]:
                    return str(author_data[key])
            if 'id' in author_data:
                return "Steam User"
        
        return "Unknown Author"
    
    def set_thumbnail(self, paintable):
        """Set the thumbnail and hide spinner"""
        if paintable:
            self.image.set_paintable(paintable)
            self.spinner.set_visible(False)
            self.spinner.stop()
    
    def on_image_clicked(self, button):
        """Handle image click for preview"""
        if hasattr(self.window, 'show_preview'):
            self.window.show_preview(self.asset)
    
    def on_download_clicked(self, button):
        """Handle download button click"""
        if hasattr(self.window, 'download_asset'):
            self.window.download_asset(self.asset, self.game_name)

class PreviewDialog(Gtk.Window):
    """Dialog for previewing full-size assets"""
    
    def __init__(self, parent, asset):
        super().__init__()
        self.set_transient_for(parent)
        self.set_modal(True)
        self.set_title("Asset Preview")
        self.set_default_size(800, 600)
        
        main_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        
        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        header.set_margin_start(12)
        header.set_margin_end(12)
        header.set_margin_top(12)
        header.set_margin_bottom(12)
        
        info_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        info_box.set_hexpand(True)
        
        width = asset.get('width', '?')
        height = asset.get('height', '?')
        style = asset.get('style', 'default').title()
        
        author_name = "Unknown"
        if 'author' in asset and asset['author']:
            author_data = asset['author']
            if isinstance(author_data, str):
                if author_data.isdigit() and len(author_data) > 10:
                    author_name = "Steam User"
                elif re.match(r'^[a-f0-9]{17,}$', author_data):
                    author_name = "Steam User"
                else:
                    author_name = author_data
            elif isinstance(author_data, dict):
                for key in ['name', 'username', 'display_name', 'nickname']:
                    if key in author_data and author_data[key]:
                        author_name = str(author_data[key])
                        break
        
        title_label = Gtk.Label(label=f"Asset Preview - {width}×{height} • {style}")
        title_label.set_halign(Gtk.Align.START)
        title_label.set_css_classes(["title-3"])
        info_box.append(title_label)
        
        author_label = Gtk.Label(label=f"By {author_name}")
        author_label.set_halign(Gtk.Align.START)
        author_label.set_css_classes(["dim-label"])
        info_box.append(author_label)
        
        header.append(info_box)
        
        close_btn = Gtk.Button(label="Close")
        close_btn.set_css_classes(["pill"])
        close_btn.connect('clicked', lambda btn: self.close())
        header.append(close_btn)
        
        main_box.append(header)
        
        separator = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
        main_box.append(separator)
        
        image_scroll = Gtk.ScrolledWindow()
        image_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        image_scroll.set_vexpand(True)
        image_scroll.set_hexpand(True)
        
        self.image = Gtk.Picture()
        self.image.set_can_shrink(True)
        self.image.set_content_fit(Gtk.ContentFit.CONTAIN)
        self.image.set_halign(Gtk.Align.CENTER)
        self.image.set_valign(Gtk.Align.CENTER)
        
        image_scroll.set_child(self.image)
        main_box.append(image_scroll)
        
        self.set_child(main_box)
        
        self.load_full_image(asset)
    
    def load_full_image(self, asset):
        """Load the full-size image"""
        self.spinner = Gtk.Spinner()
        self.spinner.set_size_request(48, 48)
        self.spinner.start()
        self.spinner.set_halign(Gtk.Align.CENTER)
        self.spinner.set_valign(Gtk.Align.CENTER)
        
        thread = threading.Thread(target=self.load_image_thread, args=(asset,))
        thread.daemon = True
        thread.start()
    
    def load_image_thread(self, asset):
        """Background thread for loading full image"""
        full_url = asset.get('url', asset.get('thumb'))
        if not full_url:
            return
        
        parent = self.get_transient_for()
        if parent and hasattr(parent, 'api') and parent.api:
            image_data = parent.api.download_image(full_url)
            
            if image_data:
                GLib.idle_add(self.set_preview_image, image_data)
    
    def set_preview_image(self, image_data):
        """Set the preview image"""
        try:
            pil_image = Image.open(BytesIO(image_data))
            
            if pil_image.mode != 'RGBA':
                pil_image = pil_image.convert('RGBA')
            
            width, height = pil_image.size
            data = pil_image.tobytes()
            
            texture = Gdk.MemoryTexture.new(
                width, height,
                Gdk.MemoryFormat.R8G8B8A8_PREMULTIPLIED,
                GLib.Bytes(data),
                width * 4
            )
            
            self.image.set_paintable(texture)
        except Exception as e:
            print(f"Error setting preview: {e}")

class ColorSwatch(Gtk.Button):
    """A color swatch button that shows current color and opens color picker"""
    
    def __init__(self, initial_color="#3584e4", label="Color"):
        super().__init__()
        self._color = initial_color
        self.label = label
        self.set_size_request(60, 60)
        self.set_css_classes(["color-swatch"])
        self.connect('clicked', self.on_clicked)
        self.update_color()
    
    def update_color(self):
        """Update the button's color"""
        self.css_provider = Gtk.CssProvider()
        self.css_provider.load_from_data(f"""
            button.color-swatch {{
                background-color: {self._color};
                border: 2px solid @borders;
                border-radius: 12px;
                min-width: 60px;
                min-height: 60px;
                box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            }}
            button.color-swatch:hover {{
                border-color: @accent_bg_color;
                box-shadow: 0 4px 8px rgba(0,0,0,0.2);
            }}
        """.encode())
        
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(),
            self.css_provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
        
        self.set_tooltip_text(f"{self.label}: {self._color}")
    
    def set_color(self, color):
        """Set the current color"""
        self._color = color
        self.update_color()
    
    def get_color(self):
        """Get the current color"""
        return self._color
    
    def on_clicked(self, button):
        """Open color picker dialog"""
        dialog = Gtk.ColorDialog()
        dialog.set_title(f"Choose {self.label}")
        dialog.set_with_alpha(False)
        
        rgba = Gdk.RGBA()
        rgba.parse(self._color)
        
        dialog.choose_rgba(self.get_root(), rgba, None, self.on_color_selected)
    
    def on_color_selected(self, dialog, result):
        """Handle color selection"""
        try:
            rgba = dialog.choose_rgba_finish(result)
            if rgba:
                color_hex = "#{:02x}{:02x}{:02x}".format(
                    int(rgba.red * 255),
                    int(rgba.green * 255),
                    int(rgba.blue * 255)
                )
                self.set_color(color_hex)
                
                parent = self.get_parent()
                while parent:
                    if hasattr(parent, 'on_color_changed'):
                        parent.on_color_changed(self.label, color_hex)
                        break
                    parent = parent.get_parent()
        except Exception as e:
            print(f"Color selection error: {e}")

class SettingsDialog(Gtk.Window):
    """Settings dialog for theme and API configuration"""
    
    def __init__(self, parent):
        super().__init__()
        self.parent = parent
        self.set_transient_for(parent)
        self.set_modal(True)
        self.set_title("Settings")
        self.set_default_size(600, 650)
        
        # Load current settings
        self.current_theme = parent.config.get('theme', 'system')
        self.current_accent = parent.config.get('accent_color', '#3584e4')
        self.current_background = parent.config.get('background_color', '@window_bg_color')
        self.current_api_key = parent.config.get('api_key', '')
        self.current_max_assets = parent.config.get('max_assets', 40)
        
        self.setup_ui()
    
    def setup_ui(self):
        """Setup the settings UI"""
        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scrolled.set_propagate_natural_height(True)
        scrolled.set_propagate_natural_width(True)
        
        main_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        main_box.set_margin_start(24)
        main_box.set_margin_end(24)
        main_box.set_margin_top(24)
        main_box.set_margin_bottom(24)
        
        # Header
        header_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        header_box.set_margin_bottom(8)
        
        title = Gtk.Label(label="Settings")
        title.set_halign(Gtk.Align.START)
        title.set_hexpand(True)
        title.set_css_classes(["title-1"])
        header_box.append(title)
        
        close_btn = Gtk.Button(label="Close")
        close_btn.set_css_classes(["pill"])
        close_btn.connect('clicked', lambda btn: self.close())
        header_box.append(close_btn)
        
        main_box.append(header_box)
        
        # API Key Section
        api_section = self.create_section("API Configuration", "dialog-password-symbolic")
        
        api_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        
        self.api_entry = Gtk.Entry()
        self.api_entry.set_placeholder_text("Enter your SteamGridDB API key...")
        self.api_entry.set_hexpand(True)
        if self.current_api_key:
            self.api_entry.set_text(self.current_api_key)
        api_box.append(self.api_entry)
        
        api_info = Gtk.Label(label="Get your API key from steamgriddb.com/profile/preferences/api")
        api_info.set_halign(Gtk.Align.START)
        api_info.set_css_classes(["dim-label", "caption"])
        api_info.set_wrap(True)
        api_info.set_margin_top(4)
        
        api_section.append(api_box)
        api_section.append(api_info)
        main_box.append(api_section)
        
        # Asset Settings Section
        asset_section = self.create_section("Asset Settings", "image-x-generic-symbolic")
        
        max_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        max_box.set_margin_top(8)
        
        max_label = Gtk.Label(label="Maximum assets to load:")
        max_label.set_halign(Gtk.Align.START)
        max_label.set_hexpand(True)
        max_box.append(max_label)
        
        adjustment = Gtk.Adjustment(
            value=self.current_max_assets,
            lower=10,
            upper=200,
            step_increment=10,
            page_increment=20,
            page_size=0
        )
        
        self.max_spinner = Gtk.SpinButton()
        self.max_spinner.set_adjustment(adjustment)
        self.max_spinner.set_value(self.current_max_assets)
        self.max_spinner.set_width_chars(5)
        max_box.append(self.max_spinner)
        
        asset_section.append(max_box)
        
        max_info = Gtk.Label(label="Higher values may impact performance. Recommended: 20-50")
        max_info.set_halign(Gtk.Align.START)
        max_info.set_css_classes(["dim-label", "caption"])
        max_info.set_wrap(True)
        max_info.set_margin_top(4)
        asset_section.append(max_info)
        
        main_box.append(asset_section)
        
        # Appearance Section
        appearance_section = self.create_section("Appearance", "emblem-system-symbolic")
        
        theme_label = Gtk.Label(label="Application Theme")
        theme_label.set_halign(Gtk.Align.START)
        theme_label.set_css_classes(["title-4"])
        theme_label.set_margin_top(8)
        appearance_section.append(theme_label)
        
        theme_buttons = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        theme_buttons.set_homogeneous(True)
        theme_buttons.set_margin_top(4)
        
        themes = [
            ("System", "system", "computer-symbolic"),
            ("Light", "light", "display-brightness-symbolic"),
            ("Dark", "dark", "night-light-symbolic")
        ]
        
        self.theme_toggles = {}
        
        for name, value, icon in themes:
            btn = Gtk.ToggleButton()
            btn.set_css_classes(["pill"])
            
            btn_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            btn_box.set_margin_top(8)
            btn_box.set_margin_bottom(8)
            
            icon_img = Gtk.Image.new_from_icon_name(icon)
            icon_img.set_pixel_size(24)
            icon_img.set_halign(Gtk.Align.CENTER)
            btn_box.append(icon_img)
            
            label = Gtk.Label(label=name)
            label.set_halign(Gtk.Align.CENTER)
            label.set_css_classes(["caption"])
            btn_box.append(label)
            
            btn.set_child(btn_box)
            btn.connect('toggled', self.on_theme_changed, value)
            
            if value == self.current_theme:
                btn.set_active(True)
            
            self.theme_toggles[value] = btn
            theme_buttons.append(btn)
        
        appearance_section.append(theme_buttons)
        
        colors_label = Gtk.Label(label="Custom Colors")
        colors_label.set_halign(Gtk.Align.START)
        colors_label.set_css_classes(["title-4"])
        colors_label.set_margin_top(16)
        appearance_section.append(colors_label)
        
        pickers_grid = Gtk.Grid()
        pickers_grid.set_row_spacing(12)
        pickers_grid.set_column_spacing(16)
        pickers_grid.set_margin_top(8)
        
        accent_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        accent_label = Gtk.Label(label="Accent Color")
        accent_label.set_halign(Gtk.Align.CENTER)
        accent_label.set_css_classes(["caption"])
        accent_box.append(accent_label)
        
        self.accent_swatch = ColorSwatch(self.current_accent, "Accent Color")
        accent_box.append(self.accent_swatch)
        
        reset_accent_btn = Gtk.Button(label="Reset")
        reset_accent_btn.set_css_classes(["pill"])
        reset_accent_btn.set_halign(Gtk.Align.CENTER)
        reset_accent_btn.connect('clicked', self.on_reset_accent)
        accent_box.append(reset_accent_btn)
        
        pickers_grid.attach(accent_box, 0, 0, 1, 1)
        
        bg_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        bg_label = Gtk.Label(label="Background Color")
        bg_label.set_halign(Gtk.Align.CENTER)
        bg_label.set_css_classes(["caption"])
        bg_box.append(bg_label)
        
        self.bg_swatch = ColorSwatch(self.current_background, "Background Color")
        bg_box.append(self.bg_swatch)
        
        reset_bg_btn = Gtk.Button(label="Reset")
        reset_bg_btn.set_css_classes(["pill"])
        reset_bg_btn.set_halign(Gtk.Align.CENTER)
        reset_bg_btn.connect('clicked', self.on_reset_background)
        bg_box.append(reset_bg_btn)
        
        pickers_grid.attach(bg_box, 1, 0, 1, 1)
        
        appearance_section.append(pickers_grid)
        
        presets_label = Gtk.Label(label="Quick Presets")
        presets_label.set_halign(Gtk.Align.START)
        presets_label.set_css_classes(["title-4"])
        presets_label.set_margin_top(16)
        appearance_section.append(presets_label)
        
        presets_flow = Gtk.FlowBox()
        presets_flow.set_max_children_per_line(8)
        presets_flow.set_selection_mode(Gtk.SelectionMode.NONE)
        presets_flow.set_row_spacing(6)
        presets_flow.set_column_spacing(6)
        presets_flow.set_margin_top(8)
        
        preset_colors = [
            "#3584e4", "#33d17a", "#ff7800", "#e01b24",
            "#9141ac", "#f66151", "#f5c211", "#865e3c",
            "#219ebc", "#8338ec", "#ff006e", "#3a86ff",
            "#06d6a0", "#ef476f", "#ffd166", "#118ab2"
        ]
        
        for color in preset_colors:
            preset_btn = Gtk.Button()
            preset_btn.set_size_request(28, 28)
            preset_btn.set_tooltip_text(color)
            preset_btn.connect('clicked', self.on_preset_clicked, color)
            
            css_provider = Gtk.CssProvider()
            css_provider.load_from_data(f"""
                button.preset-{color[1:]} {{
                    background-color: {color};
                    border: 2px solid transparent;
                    border-radius: 14px;
                    min-width: 28px;
                    min-height: 28px;
                }}
                button.preset-{color[1:]}:hover {{
                    border-color: white;
                    box-shadow: 0 0 8px {color};
                }}
            """.encode())
            
            Gtk.StyleContext.add_provider_for_display(
                Gdk.Display.get_default(),
                css_provider,
                Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
            )
            
            preset_btn.set_css_classes([f"preset-{color[1:]}"])
            presets_flow.append(preset_btn)
        
        appearance_section.append(presets_flow)
        main_box.append(appearance_section)
        
        save_btn = Gtk.Button(label="Save Settings")
        save_btn.set_css_classes(["suggested-action", "pill"])
        save_btn.set_halign(Gtk.Align.CENTER)
        save_btn.set_margin_top(16)
        save_btn.connect('clicked', self.on_save_settings)
        main_box.append(save_btn)
        
        scrolled.set_child(main_box)
        self.set_child(scrolled)
    
    def create_section(self, title, icon_name):
        """Create a settings section with header"""
        section = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        
        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        header.set_margin_bottom(4)
        
        icon = Gtk.Image.new_from_icon_name(icon_name)
        icon.set_pixel_size(20)
        header.append(icon)
        
        label = Gtk.Label(label=title)
        label.set_halign(Gtk.Align.START)
        label.set_css_classes(["title-3"])
        header.append(label)
        
        section.append(header)
        
        separator = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
        separator.set_margin_top(4)
        separator.set_margin_bottom(4)
        section.append(separator)
        
        return section
    
    def on_theme_changed(self, button, theme):
        """Handle theme change"""
        if button.get_active():
            self.current_theme = theme
    
    def on_color_changed(self, label, color):
        """Handle color change from swatch"""
        if "Accent" in label:
            self.current_accent = color
        elif "Background" in label:
            self.current_background = color
    
    def on_reset_accent(self, button):
        """Reset accent to default"""
        self.current_accent = "#3584e4"
        self.accent_swatch.set_color(self.current_accent)
    
    def on_reset_background(self, button):
        """Reset background to default"""
        self.current_background = "@window_bg_color"
        self.bg_swatch.set_color(self.current_background)
    
    def on_preset_clicked(self, button, color):
        """Handle preset color click"""
        self.current_accent = color
        self.accent_swatch.set_color(color)
    
    def on_save_settings(self, button):
        """Save settings and close"""
        if hasattr(self.parent, 'save_settings'):
            self.parent.save_settings(
                theme=self.current_theme,
                accent_color=self.current_accent,
                background_color=self.current_background,
                api_key=self.api_entry.get_text().strip(),
                max_assets=int(self.max_spinner.get_value())
            )
        self.close()

class SteamGridGrabberWindow(Gtk.ApplicationWindow):
    """Main application window"""
    
    def __init__(self, app):
        super().__init__(application=app)
        
        self.api = None
        self.current_assets = []
        self.current_asset_type = 'grids'
        self.current_game_name = ""
        self._initializing = True
        
        # Load config
        self.config = self.load_config()
        self.max_assets = self.config.get('max_assets', 40)
        
        self.set_title("SteamGrid Grabber")
        self.set_default_size(1100, 750)
        self.setup_ui()
        self.apply_theme()
        self.load_api_key()
        
        self._initializing = False
    
    def load_config(self):
        """Load configuration from file"""
        config_dir = Path.home() / '.config' / 'steamgrid-grabber'
        config_dir.mkdir(parents=True, exist_ok=True)
        config_file = config_dir / 'config.json'
        
        default_config = {
            'api_key': '',
            'theme': 'system',
            'accent_color': '#3584e4',
            'background_color': '@window_bg_color',
            'max_assets': 40
        }
        
        if config_file.exists():
            try:
                with open(config_file, 'r') as f:
                    config = json.load(f)
                    for key, value in default_config.items():
                        if key not in config:
                            config[key] = value
                    return config
            except Exception as e:
                print(f"Error loading config: {e}")
        
        return default_config
    
    def save_config(self):
        """Save configuration to file"""
        config_dir = Path.home() / '.config' / 'steamgrid-grabber'
        config_dir.mkdir(parents=True, exist_ok=True)
        config_file = config_dir / 'config.json'
        
        try:
            with open(config_file, 'w') as f:
                json.dump(self.config, f, indent=2)
        except Exception as e:
            print(f"Error saving config: {e}")
    
    def save_settings(self, theme, accent_color, background_color, api_key, max_assets):
        """Save all settings"""
        self.config['theme'] = theme
        self.config['accent_color'] = accent_color
        self.config['background_color'] = background_color
        self.config['max_assets'] = max_assets
        self.max_assets = max_assets
        
        if api_key and api_key != self.config.get('api_key', ''):
            self.config['api_key'] = api_key
            self.api = SteamGridAPI(api_key)
        
        self.save_config()
        self.apply_theme()
        self.update_status("Settings saved successfully")
    
    def apply_theme(self):
        """Apply the current theme settings"""
        settings = Gtk.Settings.get_default()
        
        if self.config['theme'] == 'dark':
            settings.set_property("gtk-application-prefer-dark-theme", True)
        elif self.config['theme'] == 'light':
            settings.set_property("gtk-application-prefer-dark-theme", False)
        
        self.apply_custom_css()
    
    def apply_custom_css(self):
        """Apply custom CSS with user colors"""
        accent = self.config.get('accent_color', '#3584e4')
        background = self.config.get('background_color', '@window_bg_color')
        
        css_provider = Gtk.CssProvider()
        css_provider.load_from_data(f"""
            window {{
                background-color: {background};
            }}
            .content-view {{
                background-color: alpha({background}, 0.5);
            }}
            .card {{
                background: alpha({background}, 0.8);
                border-radius: 12px;
                box-shadow: 0 1px 3px rgba(0,0,0,0.12), 0 1px 2px rgba(0,0,0,0.24);
                margin: 8px;
                padding: 0px;
            }}
            .game-card {{
                background: alpha({background}, 0.8);
                border-radius: 8px;
                margin: 4px 8px;
                padding: 12px;
                transition: all 0.2s ease;
            }}
            .game-card:hover {{
                background: alpha({accent}, 0.15);
            }}
            .game-card:selected {{
                background: {accent};
                color: white;
            }}
            .header-bar {{
                background: alpha(@headerbar_bg_color, 0.8);
                border-bottom: 1px solid @borders;
            }}
            .pill {{
                border-radius: 20px;
                padding: 4px 16px;
            }}
            .preview-window {{
                background: alpha(#000000, 0.9);
            }}
            .circular {{
                border-radius: 999px;
            }}
            .suggested-action {{
                background-color: {accent};
            }}
        """.encode())
        
        display = Gdk.Display.get_default()
        Gtk.StyleContext.add_provider_for_display(
            display,
            css_provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
    
    def setup_ui(self):
        """Create the modern UI layout"""
        main_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        
        # Header section
        header = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        header.set_css_classes(["header-bar"])
        header.set_margin_start(16)
        header.set_margin_end(16)
        header.set_margin_top(12)
        header.set_margin_bottom(12)
        
        # Top row with search and settings
        top_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        top_row.set_margin_bottom(8)
        
        search_icon = Gtk.Image.new_from_icon_name("system-search-symbolic")
        top_row.append(search_icon)
        
        self.search_entry = Gtk.Entry()
        self.search_entry.set_placeholder_text("Search for a game...")
        self.search_entry.set_hexpand(True)
        self.search_entry.connect('activate', self.on_search)
        top_row.append(self.search_entry)
        
        search_btn = Gtk.Button(label="Search")
        search_btn.set_css_classes(["suggested-action", "pill"])
        search_btn.connect('clicked', self.on_search)
        top_row.append(search_btn)
        
        settings_btn = Gtk.Button()
        settings_btn.set_css_classes(["pill", "flat"])
        settings_btn.set_tooltip_text("Settings")
        settings_icon = Gtk.Image.new_from_icon_name("emblem-system-symbolic")
        settings_btn.set_child(settings_icon)
        settings_btn.connect('clicked', self.show_settings)
        top_row.append(settings_btn)
        
        header.append(top_row)
        
        # Asset type selector
        type_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        
        type_label = Gtk.Label(label="Type:")
        type_label.set_margin_end(8)
        type_box.append(type_label)
        
        type_buttons = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        type_buttons.set_homogeneous(True)
        
        types = ["Grids", "Heroes", "Logos", "Icons"]
        self.type_toggles = []
        
        for i, type_name in enumerate(types):
            btn = Gtk.ToggleButton(label=type_name)
            btn.set_css_classes(["pill"])
            btn.connect('toggled', self.on_type_toggled, type_name.lower())
            if i == 0:
                btn.set_active(True)
            self.type_toggles.append(btn)
            type_buttons.append(btn)
        
        type_box.append(type_buttons)
        header.append(type_box)
        
        main_box.append(header)
        
        separator = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
        main_box.append(separator)
        
        # Content area
        self.content_paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        self.content_paned.set_wide_handle(True)
        self.content_paned.set_margin_start(12)
        self.content_paned.set_margin_end(12)
        self.content_paned.set_margin_top(8)
        self.content_paned.set_margin_bottom(8)
        
        # Left panel
        left_panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        left_panel.set_size_request(300, -1)
        
        games_header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        games_header.set_margin_start(16)
        games_header.set_margin_end(16)
        games_header.set_margin_top(8)
        games_header.set_margin_bottom(8)
        
        games_label = Gtk.Label(label="Games")
        games_label.set_halign(Gtk.Align.START)
        games_label.set_css_classes(["title-3"])
        games_header.append(games_label)
        
        left_panel.append(games_header)
        
        games_scroll = Gtk.ScrolledWindow()
        games_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        games_scroll.set_vexpand(True)
        
        self.games_list = Gtk.ListBox()
        self.games_list.set_css_classes(["content-view", "rich-list"])
        self.games_list.connect('row-selected', self.on_game_selected)
        games_scroll.set_child(self.games_list)
        left_panel.append(games_scroll)
        
        self.content_paned.set_start_child(left_panel)
        
        # Right panel
        right_panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        
        assets_header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        assets_header.set_margin_start(16)
        assets_header.set_margin_end(16)
        assets_header.set_margin_top(8)
        assets_header.set_margin_bottom(8)
        
        self.assets_title = Gtk.Label(label="Assets")
        self.assets_title.set_halign(Gtk.Align.START)
        self.assets_title.set_css_classes(["title-3"])
        assets_header.append(self.assets_title)
        
        self.assets_count = Gtk.Label(label="")
        self.assets_count.set_halign(Gtk.Align.END)
        self.assets_count.set_hexpand(True)
        self.assets_count.set_css_classes(["dim-label", "caption"])
        assets_header.append(self.assets_count)
        
        right_panel.append(assets_header)
        
        self.assets_scroll = Gtk.ScrolledWindow()
        self.assets_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.assets_scroll.set_vexpand(True)
        
        self.assets_flow = Gtk.FlowBox()
        self.assets_flow.set_max_children_per_line(4)
        self.assets_flow.set_min_children_per_line(2)
        self.assets_flow.set_selection_mode(Gtk.SelectionMode.NONE)
        self.assets_flow.set_row_spacing(8)
        self.assets_flow.set_column_spacing(8)
        self.assets_flow.set_margin_start(8)
        self.assets_flow.set_margin_end(8)
        self.assets_flow.set_valign(Gtk.Align.START)
        
        self.assets_scroll.set_child(self.assets_flow)
        right_panel.append(self.assets_scroll)
        
        self.content_paned.set_end_child(right_panel)
        
        main_box.append(self.content_paned)
        
        # Status bar
        separator2 = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
        main_box.append(separator2)
        
        status_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        status_bar.set_margin_start(16)
        status_bar.set_margin_end(16)
        status_bar.set_margin_top(8)
        status_bar.set_margin_bottom(8)
        
        self.status_label = Gtk.Label(label="Ready")
        self.status_label.set_halign(Gtk.Align.START)
        self.status_label.set_hexpand(True)
        self.status_label.set_css_classes(["dim-label"])
        status_bar.append(self.status_label)
        
        version_label = Gtk.Label(label="v3.0")
        version_label.set_css_classes(["dim-label", "caption"])
        status_bar.append(version_label)
        
        main_box.append(status_bar)
        
        self.set_child(main_box)
    
    def show_settings(self, button):
        """Show the settings dialog"""
        settings_dialog = SettingsDialog(self)
        settings_dialog.present()
    
    def show_preview(self, asset):
        """Show a preview of the asset"""
        preview = PreviewDialog(self, asset)
        preview.present()
    
    def load_api_key(self):
        """Load API key from config file"""
        api_key = self.config.get('api_key', '')
        if api_key:
            self.api = SteamGridAPI(api_key)
    
    def generate_filename(self, game_name, asset_type, asset):
        """Generate a clean filename for the asset"""
        # Clean game name - remove invalid filename characters
        clean_name = re.sub(r'[<>:"/\\|?*]', '', game_name)
        clean_name = clean_name.strip().replace(' ', '_')
        
        # Get file extension from URL
        url = asset.get('url', '')
        extension = 'png'
        if '.' in url.split('?')[0]:
            extension = url.split('?')[0].split('.')[-1].lower()
        
        # Get current date
        date_str = datetime.now().strftime("%Y-%m-%d")
        
        # Capitalize asset type
        type_name = asset_type.capitalize()
        
        # Build filename
        filename = f"{clean_name}_{type_name}_{date_str}.{extension}"
        
        return filename
    
    def on_type_toggled(self, button, type_name):
        """Handle asset type toggle"""
        if self._initializing or not button.get_active():
            return
        
        for btn in self.type_toggles:
            if btn != button:
                btn.set_active(False)
        
        self.current_asset_type = type_name
        
        if hasattr(self, 'games_list'):
            selected_row = self.games_list.get_selected_row()
            if selected_row and hasattr(selected_row, 'game_data'):
                self.load_assets_for_game(selected_row.game_data)
    
    def on_search(self, widget):
        """Handle search button click"""
        if not self.api:
            self.update_status("Please configure your API key in Settings", error=True)
            return
        
        query = self.search_entry.get_text().strip()
        if not query:
            self.update_status("Please enter a game name to search", error=True)
            return
        
        self.update_status(f"Searching for '{query}'...")
        
        while True:
            row = self.games_list.get_first_child()
            if row is None:
                break
            self.games_list.remove(row)
        
        thread = threading.Thread(target=self.search_thread, args=(query,))
        thread.daemon = True
        thread.start()
    
    def search_thread(self, query):
        """Background thread for game search"""
        results = self.api.search_games(query)
        GLib.idle_add(self.update_search_results, results)
    
    def update_search_results(self, results):
        """Update UI with search results"""
        if not results:
            self.update_status("No games found", error=True)
            return
        
        for game in results:
            card = GameCard(game)
            self.games_list.append(card)
        
        self.update_status(f"Found {len(results)} game(s)")
        
        first_row = self.games_list.get_first_child()
        if first_row:
            self.games_list.select_row(first_row)
    
    def on_game_selected(self, listbox, row):
        """Handle game selection"""
        if not row or not hasattr(row, 'game_data'):
            return
        
        # Store current game name
        self.current_game_name = row.game_data['name']
        self.load_assets_for_game(row.game_data)
    
    def load_assets_for_game(self, game):
        """Load assets for a specific game"""
        self.current_game_name = game['name']
        self.update_status(f"Loading {self.current_asset_type} for '{game['name']}'...")
        
        while True:
            child = self.assets_flow.get_first_child()
            if child is None:
                break
            self.assets_flow.remove(child)
        
        thread = threading.Thread(
            target=self.load_assets_thread,
            args=(game['id'], self.current_asset_type, self.max_assets)
        )
        thread.daemon = True
        thread.start()
    
    def load_assets_thread(self, game_id, asset_type, limit):
        """Background thread for loading assets"""
        assets = self.api.get_assets(game_id, asset_type, limit=limit)
        self.current_assets = assets
        GLib.idle_add(self.update_assets_view)
    
    def update_assets_view(self):
        """Update the assets display"""
        if not self.current_assets:
            self.assets_title.set_text("No Assets Found")
            self.assets_count.set_text("")
            self.update_status("No assets found for this game", error=True)
            return
        
        self.assets_title.set_text("Assets")
        self.assets_count.set_text(f"{len(self.current_assets)} items")
        
        for asset in self.current_assets[:self.max_assets]:
            card = AssetCard(asset, self, self.current_game_name)
            self.assets_flow.append(card)
            
            thread = threading.Thread(target=self.load_thumbnail_thread, args=(asset, card))
            thread.daemon = True
            thread.start()
        
        self.update_status(f"Loaded {len(self.current_assets[:self.max_assets])} assets")
    
    def load_thumbnail_thread(self, asset, card):
        """Load thumbnail image in background"""
        thumb_url = asset.get('thumb', asset.get('url'))
        if not thumb_url or not self.api:
            return
        
        image_data = self.api.download_image(thumb_url)
        
        if not image_data:
            full_url = asset.get('url')
            if full_url:
                image_data = self.api.download_image(full_url)
        
        if image_data:
            GLib.idle_add(self.set_thumbnail, image_data, card)
    
    def set_thumbnail(self, image_data, card):
        """Set thumbnail image on asset card"""
        try:
            pil_image = Image.open(BytesIO(image_data))
            
            if pil_image.mode != 'RGBA':
                pil_image = pil_image.convert('RGBA')
            
            pil_image.thumbnail((300, 300), Image.Resampling.LANCZOS)
            
            width, height = pil_image.size
            data = pil_image.tobytes()
            
            texture = Gdk.MemoryTexture.new(
                width, height,
                Gdk.MemoryFormat.R8G8B8A8_PREMULTIPLIED,
                GLib.Bytes(data),
                width * 4
            )
            
            card.set_thumbnail(texture)
        except Exception as e:
            print(f"Error setting thumbnail: {e}")
    
    def download_asset(self, asset, game_name=""):
        """Download selected asset to disk"""
        if not asset:
            return
        
        dialog = Gtk.FileDialog()
        dialog.set_title("Save Image")
        
        # Generate clean filename
        game_name = game_name or self.current_game_name
        filename = self.generate_filename(game_name, self.current_asset_type, asset)
        dialog.set_initial_name(filename)
        
        filter_all = Gtk.FileFilter()
        filter_all.set_name("All files")
        filter_all.add_pattern("*")
        
        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(filter_all)
        dialog.set_filters(filters)
        
        def on_save(dialog, result):
            try:
                file = dialog.save_finish(result)
                if file:
                    file_path = file.get_path()
                    self.save_asset_thread(file_path, asset['url'])
            except Exception as e:
                print(f"Save dialog error: {e}")
        
        dialog.save(self, None, on_save)
    
    def save_asset_thread(self, file_path, url):
        """Save asset to disk in background thread"""
        thread = threading.Thread(target=self.save_asset, args=(file_path, url))
        thread.daemon = True
        thread.start()
    
    def save_asset(self, file_path, url):
        """Download and save asset to specified path"""
        image_data = self.api.download_image(url)
        
        if image_data:
            try:
                with open(file_path, 'wb') as f:
                    f.write(image_data)
                GLib.idle_add(self.update_status, f"Saved to {os.path.basename(file_path)}")
            except Exception as e:
                GLib.idle_add(self.update_status, f"Error saving file: {e}", True)
        else:
            GLib.idle_add(self.update_status, "Failed to download image", True)
    
    def update_status(self, message, error=False):
        """Update status bar message"""
        if error:
            self.status_label.set_markup(f'<span foreground="#ff6b6b">{message}</span>')
        else:
            self.status_label.set_text(message)

class SteamGridGrabberApp(Gtk.Application):
    """Main application class"""
    
    def __init__(self):
        super().__init__(
            application_id='com.steamgrid.grabber',
            flags=Gio.ApplicationFlags.FLAGS_NONE
        )
    
    def do_activate(self):
        """Create and show the main window"""
        window = SteamGridGrabberWindow(self)
        window.present()

def main():
    """Entry point for the application"""
    app = SteamGridGrabberApp()
    return app.run(None)

if __name__ == '__main__':
    main()