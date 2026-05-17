#!/usr/bin/env python3
"""
Script to convert SDF world file to occupancy grid map (PNG + YAML)
"""

import xml.etree.ElementTree as ET
import numpy as np
from PIL import Image
import math
import os

class SDFToMap:
    def __init__(self, sdf_file, resolution=0.02, map_size=800):
        """
        Initialize converter
        Args:
            sdf_file: path to SDF file
            resolution: map resolution in meters/pixel
            map_size: map size in pixels
        """
        self.sdf_file = sdf_file
        self.resolution = resolution
        self.map_size = map_size
        self.objects = []
        self.parse_sdf()
        
    def parse_sdf(self):
        """Parse SDF file and extract object positions and sizes"""
        tree = ET.parse(self.sdf_file)
        root = tree.getroot()
        
        # Find all models in the world
        for model in root.findall('.//model'):
            model_name = model.get('name')
            
            # Skip ground plane and room floor
            if any(skip in model_name.lower() for skip in ['ground', 'room']):
                continue
                
            # Get pose (position and rotation)
            pose_elem = model.find('pose')
            if pose_elem is not None and pose_elem.text:
                pose_data = pose_elem.text.strip().split()
                x, y = float(pose_data[0]), float(pose_data[1])
                
                # Find all collision geometries
                for collision in model.findall('.//collision'):
                    geometry = collision.find('geometry')
                    if geometry is not None:
                        box = geometry.find('box')
                        if box is not None:
                            size_elem = box.find('size')
                            if size_elem is not None and size_elem.text:
                                size_data = size_elem.text.strip().split()
                                width, depth = float(size_data[0]), float(size_data[1])
                                
                                self.objects.append({
                                    'name': model_name,
                                    'x': x,
                                    'y': y,
                                    'width': width,
                                    'depth': depth
                                })
                                print(f"Added {model_name}: x={x}, y={y}, w={width}, d={depth}")
    
    def create_occupancy_grid(self):
        """Create occupancy grid from objects"""
        # Create empty grid (255 = free)
        grid = np.ones((self.map_size, self.map_size), dtype=np.uint8) * 255
        
        # Map world coordinates to grid
        center_offset = (self.map_size / 2.0) * self.resolution
        
        # Draw obstacles with thickness
        for obj in self.objects:
            x_center = obj['x']
            y_center = obj['y']
            half_width = obj['width'] / 2.0
            half_depth = obj['depth'] / 2.0
            
            # Add padding for better visibility
            padding = 0.05  # 5cm padding
            half_width += padding
            half_depth += padding
            
            # Get bounds
            x_min = x_center - half_width
            x_max = x_center + half_width
            y_min = y_center - half_depth
            y_max = y_center + half_depth
            
            # Convert to grid coordinates
            grid_x_min = int((x_min + center_offset) / self.resolution)
            grid_x_max = int((x_max + center_offset) / self.resolution)
            grid_y_min = int((y_min + center_offset) / self.resolution)
            grid_y_max = int((y_max + center_offset) / self.resolution)
            
            # Clamp to grid bounds
            grid_x_min = max(0, min(self.map_size - 1, grid_x_min))
            grid_x_max = max(0, min(self.map_size - 1, grid_x_max))
            grid_y_min = max(0, min(self.map_size - 1, grid_y_min))
            grid_y_max = max(0, min(self.map_size - 1, grid_y_max))
            
            # Fill grid with occupied cells
            grid[grid_y_min:grid_y_max+1, grid_x_min:grid_x_max+1] = 0
            
            # Add contour for walls
            if any(wall in obj['name'].lower() for wall in ['wall', 'door']):
                # Make walls thicker
                thickness = 3
                grid[max(0, grid_y_min-thickness):min(self.map_size, grid_y_max+thickness+1), 
                     max(0, grid_x_min-thickness):min(self.map_size, grid_x_max+thickness+1)] = 0
        
        return grid
    
    def save_map(self, output_prefix):
        """Save map as PNG and YAML files"""
        grid = self.create_occupancy_grid()
        
        # Flip Y axis for display (ROS convention)
        grid = np.flipud(grid)
        
        # Save as PNG (invert colors: 0=free, 255=occupied for standard format)
        pgm_data = 255 - grid  # Invert: free=255 (white), occupied=0 (black)
        
        # Save PGM file (portable graymap)
        pgm_file = f"{output_prefix}.pgm"
        Image.fromarray(pgm_data, mode='L').save(pgm_file)
        print(f"Saved map image: {pgm_file}")
        
        # Calculate origin (bottom-left corner in world coordinates)
        center_offset = (self.map_size / 2.0) * self.resolution
        origin_x = -center_offset
        origin_y = -center_offset
        
        # Save YAML file (map metadata)
        yaml_file = f"{output_prefix}.yaml"
        yaml_content = f"""image: {os.path.basename(pgm_file)}
resolution: {self.resolution}
origin: [{origin_x}, {origin_y}, 0.0]
negate: 0
occupied_thresh: 0.65
free_thresh: 0.196
"""
        with open(yaml_file, 'w') as f:
            f.write(yaml_content)
        print(f"Saved map metadata: {yaml_file}")
        
        return pgm_file, yaml_file


def main():
    # Path to SDF file
    sdf_file = os.path.expanduser('~/ROS2_4wheel_autonomous_robot/src/robot_description/models/myWorld/boxes_world.sdf')
    
    # Output path
    output_dir = os.path.expanduser('~/ROS2_4wheel_autonomous_robot/src/robot_slam/maps')
    os.makedirs(output_dir, exist_ok=True)
    output_prefix = os.path.join(output_dir, 'sdf_generated_map')
    
    # Create converter (higher resolution and larger map for more detail)
    converter = SDFToMap(sdf_file, resolution=0.02, map_size=800)
    
    # Generate and save map
    converter.save_map(output_prefix)
    
    print(f"\n✓ Map generated successfully!")
    print(f"  - Image: {output_prefix}.pgm")
    print(f"  - Metadata: {output_prefix}.yaml")


if __name__ == '__main__':
    main()
