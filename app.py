"""
AI Image Upscaler - Main Application
=====================================
A desktop application for AI-powered image upscaling with preview and discard functionality.

Features:
- Upload JPG/PNG images
- AI enhancement using Real-ESRGAN
- Preset resolutions (5K, 6K, 7K, 8K) or custom dimensions
- Preview enhanced image before saving
- Download or discard enhanced image
"""

import customtkinter as ctk
from tkinter import filedialog, messagebox
from PIL import Image, ImageTk
import threading
import os

# Import our AI modules
from ai import (
    create_super_resolution_model,
    resize_to_preset,
    resize_image_with_aspect_ratio,
    get_available_presets,
    get_image_info,
    validate_dimensions
)


class AIImageUpscalerApp:
    """
    Main application class for the AI Image Upscaler.
    Manages the GUI and coordinates image processing operations.
    """
    
    def __init__(self):
        """Initialize the application window and components."""
        
        # Set appearance and color theme
        ctk.set_appearance_mode("dark")  # Dark mode
        ctk.set_default_color_theme("blue")  # Blue accent color
        
        # Create main window
        self.window = ctk.CTk()
        self.window.title("AI Image Upscaler 🚀")
        # Use a height that fits common laptop screens so bottom buttons (Download/Discard)
        # are not rendered off-screen on 1366×768 displays.
        self.window.geometry("1200x750")
        self.window.minsize(1100, 700)
        
        # Application state variables
        self.original_image = None  # PIL Image: Original uploaded image
        self.enhanced_image = None  # PIL Image: AI-enhanced image
        self.current_preview_image = None  # PIL Image: Current image in preview
        self.ai_model = None  # Real-ESRGAN model instance
        self.is_processing = False  # Flag to prevent multiple simultaneous operations
        self.cancel_requested = False  # Flag to cancel ongoing processing
        
        # Initialize UI components
        self.setup_ui()
        
        # Initialize AI model in background
        self.initialize_ai_model()
    
    def setup_ui(self):
        """Create and layout all UI components."""
        
        # Main container with padding
        main_container = ctk.CTkFrame(self.window)
        main_container.pack(fill="both", expand=True, padx=20, pady=20)
        
        # ===== LEFT PANEL: Controls =====
        # Make this a scrollable frame so that on smaller screens
        # you can always scroll down to the Download button.
        left_panel = ctk.CTkScrollableFrame(main_container, width=380)
        left_panel.pack(side="left", fill="y", padx=(0, 10))
        
        # Title
        title_label = ctk.CTkLabel(
            left_panel,
            text="🎨 AI Image Upscaler",
            font=ctk.CTkFont(size=24, weight="bold")
        )
        title_label.pack(pady=(20, 30))
        
        # Upload Section
        upload_frame = ctk.CTkFrame(left_panel)
        upload_frame.pack(fill="x", padx=20, pady=10)
        
        upload_label = ctk.CTkLabel(
            upload_frame,
            text="📁 Upload Image",
            font=ctk.CTkFont(size=16, weight="bold")
        )
        upload_label.pack(pady=(10, 5))
        
        self.upload_button = ctk.CTkButton(
            upload_frame,
            text="Select Image (JPG/PNG)",
            command=self.upload_image,
            height=40,
            font=ctk.CTkFont(size=14)
        )
        self.upload_button.pack(pady=(5, 10), padx=10, fill="x")
        
        # Image info label
        self.image_info_label = ctk.CTkLabel(
            upload_frame,
            text="No image loaded",
            font=ctk.CTkFont(size=11),
            text_color="gray"
        )
        self.image_info_label.pack(pady=(0, 10))
        
        # Resolution Section
        resolution_frame = ctk.CTkFrame(left_panel)
        resolution_frame.pack(fill="x", padx=20, pady=10)
        
        resolution_label = ctk.CTkLabel(
            resolution_frame,
            text="📐 Target Resolution",
            font=ctk.CTkFont(size=16, weight="bold")
        )
        resolution_label.pack(pady=(10, 5))
        
        # Preset dropdown
        preset_label = ctk.CTkLabel(
            resolution_frame,
            text="Preset:",
            font=ctk.CTkFont(size=12)
        )
        preset_label.pack(anchor="w", padx=10, pady=(5, 2))
        
        self.preset_var = ctk.StringVar(value="5K")
        presets = get_available_presets()
        self.preset_dropdown = ctk.CTkOptionMenu(
            resolution_frame,
            values=presets,
            variable=self.preset_var,
            command=self.on_preset_change,
            height=35
        )
        self.preset_dropdown.pack(fill="x", padx=10, pady=5)
        
        # OR divider
        or_label = ctk.CTkLabel(
            resolution_frame,
            text="— OR —",
            font=ctk.CTkFont(size=11),
            text_color="gray"
        )
        or_label.pack(pady=10)
        
        # Custom dimensions
        custom_label = ctk.CTkLabel(
            resolution_frame,
            text="Custom Dimensions:",
            font=ctk.CTkFont(size=12)
        )
        custom_label.pack(anchor="w", padx=10, pady=(5, 2))
        
        # Width input
        width_frame = ctk.CTkFrame(resolution_frame, fg_color="transparent")
        width_frame.pack(fill="x", padx=10, pady=2)
        
        width_label = ctk.CTkLabel(width_frame, text="Width:", width=60, anchor="w")
        width_label.pack(side="left")
        
        self.width_entry = ctk.CTkEntry(width_frame, placeholder_text="e.g., 3840")
        self.width_entry.pack(side="left", fill="x", expand=True, padx=(5, 0))
        
        # Height input
        height_frame = ctk.CTkFrame(resolution_frame, fg_color="transparent")
        height_frame.pack(fill="x", padx=10, pady=2)
        
        height_label = ctk.CTkLabel(height_frame, text="Height:", width=60, anchor="w")
        height_label.pack(side="left")
        
        self.height_entry = ctk.CTkEntry(height_frame, placeholder_text="e.g., 2160")
        self.height_entry.pack(side="left", fill="x", expand=True, padx=(5, 0))
        
        # Spacer
        ctk.CTkLabel(resolution_frame, text="").pack(pady=5)
        
        # Enhance Button
        self.enhance_button = ctk.CTkButton(
            left_panel,
            text="✨ Enhance Image",
            command=self.enhance_image,
            height=50,
            font=ctk.CTkFont(size=16, weight="bold"),
            fg_color="#2ECC71",
            hover_color="#27AE60",
            state="disabled"
        )
        self.enhance_button.pack(pady=(20, 5), padx=20, fill="x")
        
        # Cancel Button (initially hidden)
        self.cancel_button = ctk.CTkButton(
            left_panel,
            text="⛔ Cancel Processing",
            command=self.cancel_processing,
            height=40,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#E67E22",
            hover_color="#D35400",
            state="disabled"
        )
        self.cancel_button.pack(pady=(5, 15), padx=20, fill="x")
        
        # Download Buttons - placed above status/progress so they are always visible
        download_frame = ctk.CTkFrame(left_panel)
        download_frame.pack(fill="x", padx=15, pady=(10, 10))
        
        download_title = ctk.CTkLabel(
            download_frame,
            text="💾 Save Enhanced Image",
            font=ctk.CTkFont(size=14, weight="bold")
        )
        download_title.pack(pady=(10, 5))
        
        self.download_button = ctk.CTkButton(
            download_frame,
            text="📥 Download",
            command=self.download_image,
            height=45,
            width=200,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#3498DB",
            hover_color="#2980B9",
            state="normal"
        )
        self.download_button.pack(pady=5, padx=8, fill="x")
        
        self.discard_button = ctk.CTkButton(
            download_frame,
            text="🗑️ Discard",
            command=self.discard_image,
            height=40,
            width=200,
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color="#E74C3C",
            hover_color="#C0392B",
            state="normal"
        )
        self.discard_button.pack(pady=(5, 10), padx=8, fill="x")

        # Progress bar
        self.progress_bar = ctk.CTkProgressBar(left_panel)
        self.progress_bar.pack(fill="x", padx=20, pady=5)
        self.progress_bar.set(0)  # Start at 0
        
        # Status label
        self.status_label = ctk.CTkLabel(
            left_panel,
            text="Ready",
            font=ctk.CTkFont(size=12),
            text_color="lightblue"
        )
        self.status_label.pack(pady=5)
        
        # ===== RIGHT PANEL: Before/After Comparison =====
        right_panel = ctk.CTkFrame(main_container)
        right_panel.pack(side="right", fill="both", expand=True)
        
        # Preview title
        preview_title = ctk.CTkLabel(
            right_panel,
            text="🖼️ Before & After Comparison",
            font=ctk.CTkFont(size=20, weight="bold")
        )
        preview_title.pack(pady=(20, 10))
        
        # Container for side-by-side images
        comparison_frame = ctk.CTkFrame(right_panel)
        comparison_frame.pack(fill="both", expand=True, padx=10, pady=10)
        
        # Left side: Original Image
        left_preview_container = ctk.CTkFrame(comparison_frame)
        left_preview_container.pack(side="left", fill="both", expand=True, padx=(10, 5))
        
        left_title = ctk.CTkLabel(
            left_preview_container,
            text="📥 Original",
            font=ctk.CTkFont(size=14, weight="bold")
        )
        left_title.pack(pady=(5, 5))
        
        self.original_preview_label = ctk.CTkLabel(
            left_preview_container,
            text="No image uploaded\n\nClick 'Select Image'",
            font=ctk.CTkFont(size=12),
            text_color="gray"
        )
        self.original_preview_label.pack(fill="both", expand=True, padx=5, pady=5)
        
        # Right side: Enhanced Image
        right_preview_container = ctk.CTkFrame(comparison_frame)
        right_preview_container.pack(side="right", fill="both", expand=True, padx=(5, 10))
        
        right_title = ctk.CTkLabel(
            right_preview_container,
            text="✨ Processed",
            font=ctk.CTkFont(size=14, weight="bold")
        )
        right_title.pack(pady=(5, 5))
        
        self.enhanced_preview_label = ctk.CTkLabel(
            right_preview_container,
            text="Not processed yet\n\nClick 'Enhance Image'",
            font=ctk.CTkFont(size=12),
            text_color="gray"
        )
        self.enhanced_preview_label.pack(fill="both", expand=True, padx=5, pady=5)
    
    def initialize_ai_model(self):
        """Initialize the Real-ESRGAN AI model in the background."""
        def load_model():
            self.update_status("Loading AI model...")
            self.ai_model = create_super_resolution_model()  # Auto-detect GPU
            success = self.ai_model.load_model(scale=4)
            if success:
                self.update_status("AI model ready ✓")
            else:
                self.update_status("Model loading failed ✗")
        
        # Load model in separate thread to avoid blocking UI
        thread = threading.Thread(target=load_model, daemon=True)
        thread.start()
    
    def upload_image(self):
        """Handle image upload via file dialog."""
        file_path = filedialog.askopenfilename(
            title="Select an image",
            filetypes=[
                ("Image files", "*.jpg *.jpeg *.png"),
                ("JPEG files", "*.jpg *.jpeg"),
                ("PNG files", "*.png"),
                ("All files", "*.*")
            ]
        )
        
        if not file_path:
            return  # User cancelled
        
        try:
            # Load image
            self.original_image = Image.open(file_path)
            
            # Convert RGBA to RGB if necessary
            if self.original_image.mode == 'RGBA':
                # Create white background
                background = Image.new('RGB', self.original_image.size, (255, 255, 255))
                background.paste(self.original_image, mask=self.original_image.split()[3])
                self.original_image = background
            elif self.original_image.mode != 'RGB':
                self.original_image = self.original_image.convert('RGB')
            
            # Get image info
            info = get_image_info(self.original_image)
            self.image_info_label.configure(
                text=f"{info['width']}×{info['height']} | {info['megapixels']} MP",
                text_color="lightgreen"
            )
            
            # Display original preview
            self.display_preview(self.original_image, "original")
            
            # Clear enhanced preview
            self.enhanced_preview_label.configure(
                image="",
                text="Not processed yet\n\nClick 'Enhance Image'",
                text_color="gray"
            )
            
            # Enable enhance button
            self.enhance_button.configure(state="normal")
            self.update_status("Image loaded successfully ✓")
            
            # Clear any previous enhanced image
            self.enhanced_image = None
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load image:\n{str(e)}")
            self.update_status("Error loading image ✗")
    
    def on_preset_change(self, choice):
        """Handle preset resolution selection."""
        # Clear custom dimension entries when preset is selected
        self.width_entry.delete(0, 'end')
        self.height_entry.delete(0, 'end')
    
    def enhance_image(self):
        """Enhance the uploaded image using AI and resize to target resolution."""
        if self.original_image is None:
            messagebox.showwarning("No Image", "Please upload an image first.")
            return
        
        if self.is_processing:
            messagebox.showinfo("Processing", "Please wait for current operation to complete.")
            return
        
        # Determine target resolution
        custom_width = self.width_entry.get().strip()
        custom_height = self.height_entry.get().strip()
        
        if custom_width and custom_height:
            # Use custom dimensions
            try:
                target_width = int(custom_width)
                target_height = int(custom_height)
                
                if not validate_dimensions(target_width, target_height):
                    messagebox.showerror(
                        "Invalid Dimensions",
                        "Please enter valid dimensions.\n"
                        "Width and height must be positive and reasonable."
                    )
                    return
                
                resize_mode = "custom"
            except ValueError:
                messagebox.showerror("Invalid Input", "Please enter valid numbers for width and height.")
                return
        else:
            # Use preset
            resize_mode = "preset"
            preset = self.preset_var.get()
        
        # Start processing in background thread
        self.is_processing = True
        self.cancel_requested = False  # Reset cancel flag
        self.enhance_button.configure(state="disabled")
        self.upload_button.configure(state="disabled")
        self.cancel_button.configure(state="normal")  # Enable cancel button
        
        def process():
            try:
                # Determine target dimensions first
                if resize_mode == "custom":
                    target_w = target_width
                    target_h = target_height
                else:
                    from ai.resize_utils import get_preset_resolution
                    target_w, target_h = get_preset_resolution(preset)
                
                source_w, source_h = self.original_image.size
                source_pixels = source_w * source_h
                target_pixels = target_w * target_h
                
                print(f"\n{'='*60}")
                print(f"Processing Strategy:")
                print(f"  Source: {source_w}×{source_h} ({source_pixels/1e6:.1f} MP)")
                print(f"  Target: {target_w}×{target_h} ({target_pixels/1e6:.1f} MP)")
                
                # Smart processing strategy
                use_ai = False
                preprocessing_needed = False
                
                # Check for cancellation
                if self.cancel_requested:
                    self.update_status("❌ Processing cancelled by user")
                    self.progress_bar.set(0)
                    return
                
                # Strategy 1: Source is much larger than target - NO AI needed (downscaling)
                if source_pixels > target_pixels * 1.5:
                    self.update_status("📐 Source is larger than target - using high-quality downscaling")
                    print(f"  Strategy: High-quality downscaling (no AI needed)")
                    use_ai = False
                    working_image = self.original_image
                    self.progress_bar.set(0.3)
                
                # Strategy 2: Source is smaller - use AI enhancement
                elif source_pixels < target_pixels:
                    use_ai = True
                    # If image is HUGE (>2048px), pre-resize it first
                    max_dimension = max(source_w, source_h)
                    if max_dimension > 2048:
                        preprocessing_needed = True
                        scale_factor = 2048 / max_dimension
                        pre_w = int(source_w * scale_factor)
                        pre_h = int(source_h * scale_factor)
                        self.update_status(f"📦 Pre-processing large image ({source_w}×{source_h} → {pre_w}×{pre_h})...")
                        print(f"  Strategy: Pre-resize then AI enhance (image too large)")
                        working_image = self.original_image.resize((pre_w, pre_h), Image.Resampling.LANCZOS)
                        self.progress_bar.set(0.2)
                    else:
                        print(f"  Strategy: Direct AI enhancement")
                        working_image = self.original_image
                        self.progress_bar.set(0.15)
                
                # Strategy 3: Source and target are similar - skip AI
                else:
                    self.update_status("📐 Source and target similar - using standard resize")
                    print(f"  Strategy: Standard resize (sizes similar)")
                    use_ai = False
                    working_image = self.original_image
                    self.progress_bar.set(0.3)
                
                print(f"{'='*60}\n")
                
                # Check for cancellation
                if self.cancel_requested:
                    self.update_status("❌ Processing cancelled by user")
                    self.progress_bar.set(0)
                    return
                
                # Apply AI enhancement if needed
                if use_ai:
                    self.update_status("🤖 AI is enhancing image (this may take a minute)...")
                    
                    if self.ai_model is None:
                        self.update_status("Initializing AI model...")
                        self.ai_model = create_super_resolution_model()  # Auto-detect GPU
                        self.ai_model.load_model(scale=4)
                    
                    # Check for cancellation before enhancement
                    if self.cancel_requested:
                        self.update_status("❌ Processing cancelled by user")
                        self.progress_bar.set(0)
                        return
                    
                    enhanced = self.ai_model.enhance_image(working_image)
                    
                    if enhanced is None:
                        raise Exception("AI enhancement failed")
                    
                    working_image = enhanced
                    
                    # Check for cancellation after enhancement
                    if self.cancel_requested:
                        self.update_status("❌ Processing cancelled by user")
                        self.progress_bar.set(0)
                        return
                
                self.progress_bar.set(0.7)
                
                # Final resize to exact target resolution
                self.update_status("📐 Finalizing to target resolution...")
                
                # Check for cancellation before resize
                if self.cancel_requested:
                    self.update_status("❌ Processing cancelled by user")
                    self.progress_bar.set(0)
                    return
                
                if resize_mode == "custom":
                    final_image = resize_image_with_aspect_ratio(
                        working_image,
                        target_width,
                        target_height,
                        maintain_aspect=True
                    )
                else:
                    final_image = resize_to_preset(
                        working_image,
                        preset,
                        maintain_aspect=True
                    )
                
                self.progress_bar.set(0.9)
                
                # Store enhanced image
                self.enhanced_image = final_image
                
                # Display enhanced preview (original already showing)
                self.update_status("Preparing preview...")
                self.display_preview(final_image, "enhanced")
                
                self.progress_bar.set(1.0)
                
                # Show appropriate completion message
                if use_ai:
                    self.update_status("✅ AI Enhancement complete! Click Download to save.")
                else:
                    self.update_status("✅ Image processed! Click Download to save.")
                
            except Exception as e:
                error_msg = f"Enhancement failed: {str(e)}"
                self.window.after(0, lambda: messagebox.showerror("Error", error_msg))
                self.update_status("Enhancement failed ✗")
                self.progress_bar.set(0)
            
            finally:
                self.is_processing = False
                self.cancel_requested = False
                self.window.after(0, lambda: self.enhance_button.configure(state="normal"))
                self.window.after(0, lambda: self.upload_button.configure(state="normal"))
                self.window.after(0, lambda: self.cancel_button.configure(state="disabled"))
        
        # Run in background thread
        thread = threading.Thread(target=process, daemon=True)
        thread.start()
    
    def cancel_processing(self):
        """Cancel the ongoing image processing operation."""
        if self.is_processing:
            self.cancel_requested = True
            self.update_status("⏹️ Cancelling... Please wait")
            self.cancel_button.configure(state="disabled")
    
    def display_preview(self, image_pil, preview_type="original"):
        """Display image in the appropriate preview area.
        
        Args:
            image_pil: PIL Image to display
            preview_type: "original" or "enhanced" to specify which preview to update
        """
        try:
            # Get preview area size (split screen, so half width)
            preview_width = 380
            preview_height = 650
            
            # Resize image to fit preview area while maintaining aspect ratio
            img_width, img_height = image_pil.size
            aspect_ratio = img_width / img_height
            
            if aspect_ratio > preview_width / preview_height:
                # Width is the limiting factor
                display_width = preview_width
                display_height = int(preview_width / aspect_ratio)
            else:
                # Height is the limiting factor
                display_height = preview_height
                display_width = int(preview_height * aspect_ratio)
            
            # Resize for display
            display_image = image_pil.resize(
                (display_width, display_height),
                Image.Resampling.LANCZOS
            )
            
            # Convert to PhotoImage
            photo = ImageTk.PhotoImage(display_image)
            
            # Update the appropriate preview label
            if preview_type == "original":
                self.original_preview_label.configure(image=photo, text="")
                self.original_preview_label.image = photo  # Keep a reference
            else:  # enhanced
                self.enhanced_preview_label.configure(image=photo, text="")
                self.enhanced_preview_label.image = photo  # Keep a reference
            
        except Exception as e:
            print(f"Error displaying preview: {str(e)}")
    
    def download_image(self):
        """Save the enhanced image via file dialog."""
        if self.enhanced_image is None:
            messagebox.showwarning("No Image", "No enhanced image to download.")
            return
        
        # Open save dialog
        file_path = filedialog.asksaveasfilename(
            title="Save enhanced image",
            defaultextension=".png",
            filetypes=[
                ("PNG files", "*.png"),
                ("JPEG files", "*.jpg *.jpeg"),
                ("All files", "*.*")
            ]
        )
        
        if not file_path:
            return  # User cancelled
        
        try:
            # Determine format from extension
            ext = os.path.splitext(file_path)[1].lower()
            
            if ext in ['.jpg', '.jpeg']:
                # Save as JPEG (RGB only, high quality)
                self.enhanced_image.convert('RGB').save(file_path, 'JPEG', quality=95)
            else:
                # Save as PNG
                self.enhanced_image.save(file_path, 'PNG')
            
            messagebox.showinfo("Success", f"Image saved successfully!\n\n{file_path}")
            self.update_status("Image downloaded ✓")
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save image:\n{str(e)}")
            self.update_status("Download failed ✗")
    
    def discard_image(self):
        """Discard the enhanced image without saving."""
        if self.enhanced_image is None:
            return
        
        # Confirm discard
        result = messagebox.askyesno(
            "Discard Image",
            "Are you sure you want to discard the enhanced image?\n\n"
            "This action cannot be undone."
        )
        
        if result:
            # Clear enhanced image
            self.enhanced_image = None
            
            # Clear enhanced preview
            self.enhanced_preview_label.configure(
                image="",
                text="Not processed yet\n\nClick 'Enhance Image'",
                text_color="gray"
            )
            
            # Reset progress bar
            self.progress_bar.set(0)
            
            self.update_status("Enhanced image discarded")
    
    def update_status(self, message):
        """Update the status label."""
        self.window.after(0, lambda: self.status_label.configure(text=message))
    
    def run(self):
        """Start the application main loop."""
        self.window.mainloop()


# ===== APPLICATION ENTRY POINT =====
if __name__ == "__main__":
    print("=" * 60)
    print("AI Image Upscaler - Desktop Application")
    print("=" * 60)
    print("Starting application...")
    print("Note: First run will download Real-ESRGAN model (~65 MB)")
    print("=" * 60)
    
    app = AIImageUpscalerApp()
    app.run()
