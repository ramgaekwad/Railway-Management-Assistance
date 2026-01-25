# 🎮 User Guide - Interactive Railway Control System

## Getting Started

Welcome to the Railway Traffic Control System! This guide will help you master all the interactive features and controls available in the system.

---

## 🚀 System Startup

### Method 1: Automatic Startup (Recommended)

1. **Double-click** `START_HERE.ps1` in the `railway_traffic_control` folder
2. Two terminal windows will open automatically:
   - **Backend Server**: Python FastAPI server on port 8000
   - **Frontend Server**: React development server on port 5173
3. Wait for both servers to fully initialize (5-10 seconds)
4. Open your browser to **http://localhost:5173**

### Method 2: Manual Startup

**Step 1: Start Backend**

```powershell
cd C:\H\Downloads\PS22\railway_traffic_control\backend
python main.py
```

Wait for: `INFO: Uvicorn running on http://0.0.0.0:8000`

**Step 2: Start Frontend**

```powershell
cd C:\H\Downloads\PS22\railway_traffic_control\frontend
npm run dev
```

Wait for: `Local: http://localhost:5173/`

**Step 3: Open Browser**
Navigate to: **http://localhost:5173**

### Method 3: Individual Scripts

- **Backend Only**: Run `.\start-backend.ps1`
- **Frontend Only**: Run `.\start-frontend.ps1`

---

## 🖥️ Interface Overview

### Main Screen Layout

```
┌─────────────────────────────────────────────────────────────────────────┐
│  🚂 Railway Traffic Control System                    🟢 Connected     │
├──────────────┬─────────────────────────────────────────┬────────────────┤
│              │                                         │                │
│  TRAIN LIST  │      TRACK VISUALIZATION CANVAS         │  CONTROL PANEL │
│  & CONTROLS  │                                         │                │
│              │  ┌─────────────────────────────────┐   │  System Stats  │
│  Train 1     │  │                                 │   │  • 4 Trains    │
│  🔴 EXP_001  │  │  [Station A]──🟢──[Block 1]──  │   │  • 2 Running   │
│  120 km/h    │  │      UP:   ═══🚂═══════════     │   │  • 95% OTP     │
│  🟢 Running  │  │      DOWN: ═════════════════     │   │  • 0 Conflicts │
│              │  │                                 │   │                │
│  [▶️][⏸️][🗑️] │  │  [Block 2]──🔴──[Station B]──   │   │  Add Train     │
│  Speed: ████ │  │      UP:   ═════════════════     │   │  ➕ Add Train  │
│              │  │      DOWN: ═══════════════🚂     │   │                │
│  Train 2     │  │                                 │   │  System Ctrl   │
│  🟣 FRT_002  │  │  Legend:                        │   │  ▶️ Start All  │
│  80 km/h     │  │  🟢 = Clear Signal              │   │  ⏸️ Stop All   │
│  🔴 Stopped  │  │  🟡 = Caution                   │   │  🚨 Emergency  │
│              │  │  🔴 = Stop                      │   │  🔄 Reset      │
│  [▶️][⏸️][🗑️] │  └─────────────────────────────────┘   │                │
│  Speed: ──── │                                         │                │
└──────────────┴─────────────────────────────────────────┴────────────────┘
```

---

## 🚂 Train Management

### Adding New Trains

1. **Click** the **➕ Add Train** button in the Control Panel
2. **Fill in the modal form**:
   - **Train Number**: Unique identifier (e.g., 12001, EXP_001)
   - **Train Name**: Descriptive name (e.g., "Rajdhani Express")
   - **Start Station**: Select from dropdown list of available stations
   - **Destination**: Select different station from dropdown
   - **Maximum Speed**: Set between 40-200 km/h using slider or input
3. **Click "Add Train"** to create the train
4. **Watch** it appear instantly in:
   - Train list on the left panel
   - Track visualization canvas
   - System statistics

**Example Train Creation:**

```
Train Number: 12001
Name: Mumbai Express
Start Station: New Delhi
Destination: Ghaziabad
Max Speed: 130 km/h
```

### Individual Train Controls

Each train in the left panel has its own control set:

#### Control Buttons

- **▶️ Start**: Accelerates train to 50% of maximum speed
- **⏸️ Stop**: Brings train to a gradual stop
- **🗑️ Delete**: Removes train from system (requires confirmation)

#### Speed Slider

- **Drag** the horizontal slider to adjust speed in real-time
- **Color-coded**: Red (slow) → Yellow (medium) → Green (fast)
- **Range**: 0 km/h to the train's maximum speed
- **Instant Effect**: Speed changes immediately on visualization

#### Status Indicators

- **🟢 Running**: Train is currently moving
- **🔴 Stopped**: Train is stationary
- **🚨 Emergency**: Train stopped due to emergency brake

---

## 🎛️ System-Wide Controls

### Control Panel Operations

#### ▶️ Start All Trains

- **Function**: Starts all currently stopped trains
- **Speed**: Sets each train to 50% of their maximum speed
- **Use Case**: Resume operations after maintenance or system reset

#### ⏸️ Stop All Trains

- **Function**: Gracefully stops all running trains
- **Process**: Trains decelerate safely to 0 km/h
- **Use Case**: Planned maintenance or shift changes

#### 🚨 Emergency Stop

- **Function**: Immediately stops ALL trains system-wide
- **Confirmation**: Requires clicking "Yes" in confirmation dialog
- **Effect**: Instant speed reduction to 0 km/h
- **Use Case**: Safety emergencies or critical situations

#### 🔄 Reset System

- **Function**: Clears all trains and returns to initial state
- **Confirmation**: Requires confirmation to prevent accidental reset
- **Result**: Empty track with sample trains reloaded
- **Use Case**: Start fresh or clear problematic scenarios

### Real-Time Statistics Display

The Control Panel shows live system metrics:

- **Total Trains**: Count of all trains in the system
- **Running Trains**: Count of currently moving trains
- **Active Conflicts**: Number of detected train conflicts
- **Average Speed**: System-wide average train speed
- **On-Time Performance**: Percentage of trains running on schedule

---

## 🖱️ Interactive Canvas Features

### Mouse Interactions

#### Hovering Over Trains

- **Visual Effect**: Train highlights in bright blue
- **Cursor Change**: Pointer cursor indicates clickable element
- **Information Tooltip**: Shows:
  - Train ID and name
  - Current speed
  - Priority level
  - Status (Running/Stopped)

#### Clicking on Trains

- **Selection**: Train turns orange to indicate selection
- **Synchronization**: Selected train highlights in train list panel
- **Details**: Train information updates in side panel

#### Visual Feedback System

- **Default Train Colors**:
  - 🔴 Red = Express trains (high priority)
  - 🟢 Green = Local trains (medium priority)
  - 🟣 Purple = Freight trains (low priority)
  - 🔵 Blue = Maintenance trains
- **Interaction Colors**:
  - 🔵 Bright Blue = Hover highlight
  - 🟠 Orange = Selection highlight

---

## 🚦 Understanding the Visualization

### Track Elements

#### Railway Infrastructure

- **Double Lines**: Separate UP and DOWN tracks shown as parallel rails
- **Stations**: Represented as rectangular platforms with names
- **Block Sections**: Track segments between signals
- **Junctions**: Points where tracks merge or diverge

#### Signal System Display

- **🟢 Green Circle**: Clear signal - proceed at line speed
- **🟡 Yellow Circle**: Caution signal - prepare to stop (max 60 km/h)
- **🟠 Orange Circle**: Preliminary caution - reduce speed (max 75 km/h)
- **🔴 Red Circle**: Stop signal - block ahead occupied

#### Block Section Status Overlays

- **Blue Transparent Overlay**: Block is clear and available
- **Orange Transparent Overlay**: Block is reserved for approaching train
- **Red Transparent Overlay**: Block is currently occupied by a train

### Train Movement Patterns

#### Automatic Movement

- **Continuous Motion**: Trains move automatically along their routes
- **Speed Variation**: Movement speed reflects actual train speed
- **Route Following**: Trains follow predetermined paths between stations
- **Loop Behavior**: Trains restart route when reaching destination

#### Realistic Behaviors

- **Acceleration**: Gradual speed increase when starting
- **Deceleration**: Gradual speed decrease when stopping
- **Signal Compliance**: Automatic speed reduction at yellow signals
- **Block Respect**: Trains stop automatically at occupied blocks

---

## 🚨 Safety System Operations

### Automatic Train Protection (ATP)

**How ATP Works:**

1. **Approach Detection**: System detects train approaching occupied block
2. **Signal Change**: Signal ahead turns red automatically
3. **Speed Reduction**: Train begins automatic deceleration
4. **Emergency Brake**: If needed, emergency brakes engage
5. **Safe Stop**: Train stops before entering occupied block
6. **Wait State**: Train waits until block is clear
7. **Signal Clear**: Signal turns green when block is released
8. **Resume**: Train automatically resumes movement

**Visual Indicators of ATP Activation:**

- Train color changes to indicate braking
- Speed slider shows decreasing values
- Status indicator may show "🛑 BRAKE"
- Signal ahead shows red aspect

### Conflict Detection System

**Real-Time Monitoring:**

- **Predictive Analysis**: Detects potential conflicts 5-10 minutes ahead
- **Priority Resolution**: Higher priority trains get route preference
- **Alternative Routing**: Suggests route changes to avoid conflicts
- **Alert System**: Visual and status alerts for operators

**Conflict Alert Display:**

- **Orange Warning**: Potential conflict detected
- **Red Alert**: Immediate conflict requiring action
- **Recommended Actions**: System suggests resolution steps

---

## 🔧 Connection & Status Monitoring

### WebSocket Connection Status

**Connection Indicator** (top-right corner):

- **🟢 Connected**: Real-time updates active, all systems operational
- **🔴 Disconnected**: Connection lost, trying to reconnect
- **🟡 Reconnecting**: Attempting to restore connection

**What Happens During Disconnection:**

- **Visual Updates Stop**: Train positions freeze at last known location
- **Control Commands Queue**: Commands saved and executed when reconnected
- **Automatic Reconnection**: System attempts reconnection every 5 seconds
- **Data Synchronization**: Full state refresh when connection restored

### Real-Time Data Flow

**Updated Every 500ms via WebSocket:**

- ✅ Train positions and speeds
- ✅ Signal aspect changes (Green/Yellow/Red)
- ✅ Block occupation status
- ✅ Conflict detection results
- ✅ Performance statistics
- ✅ System status and alerts

---

## 📊 Advanced Usage Scenarios

### Scenario 1: Morning Rush Hour Simulation

1. **Add Multiple Express Trains**:
   - Create 3-4 express trains (120-160 km/h)
   - Set all to same destination (major terminal)
   - Space departure times by 2-3 minutes

2. **Add Local Services**:
   - Create 2-3 local trains (60-80 km/h)
   - Set intermediate destinations
   - Mix with express services

3. **Observe Interactions**:
   - Watch priority-based overtaking
   - Note automatic signal changes
   - Monitor conflict resolution

### Scenario 2: Freight Operations

1. **Add Freight Trains**:
   - Create heavy freight trains (40-60 km/h)
   - Set lower priority levels
   - Use goods yard as destination

2. **Mix with Passenger Services**:
   - Add express passenger trains
   - Watch priority-based routing
   - Observe siding operations

### Scenario 3: Emergency Situations

1. **Create Conflict Scenario**:
   - Add trains on collision course
   - Watch ATP intervention
   - Note emergency braking

2. **Practice Emergency Procedures**:
   - Use Emergency Stop button
   - Practice system reset
   - Test individual train stops

---

## 🎯 Tips for Optimal Usage

### Performance Optimization

- **Limit Active Trains**: Keep under 10 trains for smooth performance
- **Monitor System Resources**: Close unnecessary browser tabs
- **Use Modern Browser**: Chrome, Firefox, or Edge for best performance

### Best Practices

- **Name Trains Clearly**: Use descriptive names for easy identification
- **Set Realistic Speeds**: Match speeds to train types (Express > Local > Freight)
- **Monitor Conflicts**: Watch for and resolve conflicts promptly
- **Use Priority System**: Set appropriate priorities for different train types

### Troubleshooting Common Issues

#### Trains Not Moving

- Check if train is started (green status)
- Verify speed slider is not at zero
- Ensure no conflicts are blocking movement
- Check WebSocket connection status

#### Controls Not Responding

- Verify WebSocket connection (🟢 Connected)
- Refresh browser page if disconnected
- Check if backend server is running
- Clear browser cache if needed

#### Visual Issues

- Refresh browser page
- Check browser console for JavaScript errors
- Verify both frontend and backend servers are running
- Try different browser if issues persist

---

## 📱 Keyboard Shortcuts

While the system is primarily mouse-driven, some keyboard shortcuts are available:

- **Spacebar**: Start/Stop selected train
- **Delete**: Remove selected train (with confirmation)
- **Escape**: Close modal dialogs
- **F5**: Refresh page (reconnects WebSocket)

---

## 🎨 Visual Customization

### Understanding Color Schemes

**Train Type Colors:**

- Express trains use red for high visibility and priority
- Local trains use green for standard service indication
- Freight trains use purple for low priority identification
- Special trains may use blue or other colors

**Status Colors:**

- Green indicates active, running, or safe states
- Red indicates stopped, occupied, or dangerous states
- Yellow/Orange indicates caution or warning states
- Blue indicates selection or interaction states

---

This comprehensive user guide will help you master all aspects of the Railway Traffic Control System. Start with basic train operations and gradually explore the advanced features as you become comfortable with the interface.
