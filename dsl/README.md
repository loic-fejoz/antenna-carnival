# Antenna Description Language (ADL) Specification

## 1 Overview
The Antenna Description Language (ADL) is a high-level, declarative DSL designed to describe antenna systems in terms familiar to ham radio operators. ADL abstracts away the complexities of NEC-2/4 coordinate systems and segmentation while providing enough precision for accurate electromagnetic simulation.

## 2 Design Philosophy

Human-centric: Use terminology and concepts familiar to antenna builders
Parametric: Support variables, expressions, and design iterations
Hierarchical: Compose complex antennas from simpler building blocks
Practical: Include real-world components (baluns, feedlines, matching networks)
Simulation-ready: Generate valid NEC input files automatically

## 3 Core Language Elements

### 3.1 Document Structure

```
antenna <name> {
    parameters { ... }
    geometry { ... }
    feedsystem { ... }
    environment { ... }
    analysis { ... }
}
```

### 3.2 Parameters Section

Define variables and constants used throughout the design:
```
parameters {
    frequency = 14.2 MHz          # Design frequency
    wire_diameter = 2.0 mm        # AWG equivalents supported
    element_length = 10.36 m
    spacing = lambda / 4          # Wavelength-relative
    num_elements = 3              # For arrays
    height = lambda / 2
    
    # Computed parameters
    wavelength = c / frequency
    element_halflen = element_length / 2
}
```

**Supported units**: m, cm, mm, ft, in, MHz, GHz, AWG (wire gauge)

**Built-in constants**: `c` (speed of light), `pi`, `lambda` (wavelength at design frequency)

### 3.3 Geometry Section

#### 3.3.1 Basic Wire Elements
```
geometry {
    # Simple dipole
    wire dipole {
        from: (-element_halflen, 0, height)
        to: (element_halflen, 0, height)
        diameter: wire_diameter
        segments: auto  # or explicit number
    }
    
    # Inverted V
    wire inv_v_left {
        from: (0, 0, height)
        to: (-element_halflen, 0, height - 2.0 m)
        diameter: 2.0 mm
    }
    
    wire inv_v_right {
        from: (0, 0, height)
        to: (element_halflen, 0, height - 2.0 m)
        diameter: 2.0 mm
    }
}
```

#### 3.3.2 Parametric Arrays
```
geometry {
    # Yagi array
    array yagi {
        count: num_elements
        spacing: spacing
        direction: x-axis
        
        element[0] reflector {
            type: dipole
            length: 0.51 * lambda
            diameter: wire_diameter
            position: (0, 0, height)
        }
        
        element[1] driven {
            type: dipole
            length: 0.47 * lambda
            diameter: wire_diameter
            position: (spacing, 0, height)
            fed: true
        }
        
        element[2..num_elements-1] director {
            type: dipole
            length: 0.44 * lambda
            diameter: wire_diameter
            position: (spacing * index, 0, height)
        }
    }
}
```

#### 3.3.3 Common Antenna Patterns

Pre-defined templates for common antennas:
```
geometry {
    # Dipole template
    dipole main {
        length: element_length
        height: 10 m
        orientation: horizontal  # or vertical, inverted-v, sloping
        diameter: wire_diameter
        apex_angle: 120 deg      # for inverted-V
    }
    
    # Vertical with radials
    vertical gp {
        height: quarter_wave
        radials: 32
        radial_length: quarter_wave
        radial_height: 0.1 m
        wire_diameter: 2.0 mm
    }
    
    # Loop
    loop square_loop {
        perimeter: lambda
        shape: square  # or circle, triangle, delta
        height: 3 m
        wire_diameter: 3.0 mm
        orientation: horizontal  # or vertical
    }
    
    # Helical
    helix dish_feed {
        turns: 8
        diameter: 0.3 * lambda
        pitch: 0.25 * lambda
        wire_diameter: 3.0 mm
        orientation: vertical
        ground_plane: true
    }
}
```

### 3.4 Feed System Section
```
feedsystem {
    # Feed point location
    feedpoint {
        element: main.center      # or explicit coordinates
        impedance: 50 ohms        # reference impedance
    }
    
    # Balun/Unun
    transformer {
        type: current_balun       # voltage_balun, unun, sleeve_balun
        ratio: 1:1                # or 1:4, 4:1, 9:1, etc.
        frequency_range: 14.0 - 14.35 MHz
        common_mode_impedance: 2500 ohms  # for current baluns
        
        # Physical model (optional for simulation)
        model: coaxial_choke
        turns: 8
        coil_diameter: 15 cm
    }
    
    # Feedline
    feedline {
        type: coaxial             # or bifilar, ladder_line, open_wire
        cable: RG-213             # or custom specification
        length: 20 m
        velocity_factor: 0.66
        
        # For ladder/open wire
        # spacing: 2 in
        # wire_gauge: 16 AWG
        # loss: 0.1 dB/100ft @ 14 MHz
    }
    
    # Matching network (optional)
    matching {
        type: L_network          # T_network, pi_network, stub, none
        target_impedance: 50 ohms
        frequency: frequency
        # Network synthesized automatically based on antenna impedance
    }
}
```

### 3.5 Environment Section
```
environment {
    ground {
        type: real               # perfect, real, none
        conductivity: 0.005 S/m  # typical ground
        permittivity: 13         # relative
        
        # Common presets
        # type: good_ground, average_ground, poor_ground, salt_water
    }
    
    # Nearby objects (optional)
    structures {
        building {
            position: (-20 m, 10 m, 0)
            dimensions: (15 m, 10 m, 8 m)
            material: concrete
        }
    }
    
    # Installation details
    mounting {
        mast_height: height
        mast_diameter: 5 cm
        mast_material: aluminum
    }
}
```

### 3.6 Analysis Section
```
analysis {
    frequencies {
        start: 14.0 MHz
        stop: 14.35 MHz
        step: 0.05 MHz
    }
    
    outputs {
        impedance: true
        swr: true
        gain: true
        patterns: [azimuth, elevation]
        efficiency: true
        bandwidth: true  # at 2:1 SWR
    }
    
    pattern_resolution {
        azimuth: 5 deg
        elevation: 5 deg
    }
}
```

## 4. Advanced Features

### 4.1 Conditional Geometry
```
geometry {
    if (band == "20m") {
        dipole main {
            length: 10.36 m
        }
    } else if (band == "40m") {
        dipole main {
            length: 20.5 m
        }
    }
}
```

### 4.2 Macros and Reusable Components
```
macro director(pos, len) {
    wire {
        from: (pos - len/2, 0, height)
        to: (pos + len/2, 0, height)
        diameter: wire_diameter
    }
}

geometry {
    driven_element()
    director(spacing, 0.44 * lambda)
    director(spacing * 2, 0.43 * lambda)
}
```

### 4.3 Optimization Hints
```
optimize {
    objectives {
        maximize: gain @ 14.2 MHz
        minimize: swr @ 14.0..14.35 MHz
    }
    
    variables {
        element_length: 10.0..11.0 m
        spacing: 0.15..0.25 * lambda
    }
    
    constraints {
        element_length < 12 m
        boom_length < 6 m
    }
}
```

## 5. Type System

### 5.1 Units

All physical quantities are strongly typed with units:

- **Length**: m, cm, mm, ft, in, wavelengths (lambda)
- **Frequency**: Hz, kHz, MHz, GHz
- **Impedance**: ohms (Ω)
- **Angle**: deg, rad
- **Wire gauge**: AWG
- **Conductivity**: S/m
- **Permittivity**: relative (dimensionless)

### 5.2 Automatic Unit Conversion

The language automatically converts between compatible units:
```
height = 33 ft           # Stored as meters
diameter = 14 AWG        # Converted to mm
spacing = 0.25 * lambda  # Computed based on frequency
```

## 6. Coordinate System

ADL uses a right-handed Cartesian coordinate system:

- **X-axis**: East (horizontal)
- **Y-axis**: North (horizontal)
- **Z-axis**: Up (vertical)
- **Origin**: Typically at ground level below the antenna

Antenna orientation keywords:
- `horizontal`: Parallel to ground (XY plane)
- `vertical`: Perpendicular to ground (Z-axis)
- `sloping`: Intermediate angles

## 7. Code Generation

The ADL compiler generates:

1. **NEC-2/4 input files** with proper segmentation
2. **Geometry validation** reports
3. **Parameter sweeps** for optimization
4. **Documentation** with antenna specifications
5. **3D visualization** data (JSON/OBJ formats)

### 7.1 Segmentation Strategy

The compiler automatically determines optimal wire segmentation based on:
- Wavelength (minimum 10 segments per half-wave)
- Wire diameter (length/diameter ratio considerations)
- Feed point locations (odd number of segments)
- User-specified `segments` parameter (if provided)

## 8. Example: Complete 3-Element Yagi
```
antenna three_element_yagi {
    parameters {
        frequency = 144.5 MHz     # 2m band
        boom_length = 2.5 m
        wire_diameter = 6 mm
        height = 10 m
        
        # Computed
        lambda = c / frequency
        reflector_len = 0.51 * lambda
        driven_len = 0.47 * lambda
        director_len = 0.44 * lambda
        spacing = boom_length / 2
    }
    
    geometry {
        # Reflector
        wire reflector {
            from: (-reflector_len/2, 0, height)
            to: (reflector_len/2, 0, height)
            diameter: wire_diameter
        }
        
        # Driven element
        wire driven {
            from: (-driven_len/2, spacing, height)
            to: (driven_len/2, spacing, height)
            diameter: wire_diameter
        }
        
        # Director
        wire director {
            from: (-director_len/2, boom_length, height)
            to: (director_len/2, boom_length, height)
            diameter: wire_diameter
        }
        
        # Boom (structural only, not radiating)
        wire boom {
            from: (0, 0, height)
            to: (0, boom_length, height)
            diameter: 25 mm
            material: aluminum
            conducting: false
        }
    }
    
    feedsystem {
        feedpoint {
            element: driven.center
            impedance: 50 ohms
        }
        
        transformer {
            type: current_balun
            ratio: 1:1
            model: coaxial_choke
            turns: 6
        }
        
        feedline {
            type: coaxial
            cable: LMR-400
            length: 15 m
        }
    }
    
    environment {
        ground {
            type: average_ground
        }
    }
    
    analysis {
        frequencies {
            start: 144 MHz
            stop: 146 MHz
            step: 0.25 MHz
        }
        
        outputs {
            impedance: true
            swr: true
            gain: true
            front_to_back: true
            patterns: [azimuth, elevation]
        }
    }
}
```

## 9. Standard Library
### 9.1 Built-in Antenna Templates

dipole(), inverted_v(), vertical()
yagi(), quad(), hex_beam()
loop(), magnetic_loop()
end_fed_half_wave(), off_center_fed_dipole()
ground_plane(), j_pole()
rhombic(), beverage()
helical(), spiral()

### 9.2 Material Library
Pre-defined materials with electrical properties:

Copper, aluminum, brass, steel
Various wire types and coax cables
Ground types (poor, average, good, salt water)

### 9.3 Common Frequencies
Named band constants:

band_160m, band_80m, band_40m, band_20m, etc.
vhf_low, vhf_high, uhf, etc.

## 10. Future Extensions

- Support for phased arrays and beam steering
- Integrated smith chart visualization
- VSWR-based automatic matching network synthesis
- Import/export with CAD formats (STL, STEP)
- Multi-band trap and loading coil specifications
- Pattern overlap analysis for multi-antenna installations
