function parking_fuzzy_demo()
%PARKING_FUZZY_DEMO Minimal fuzzy parking simulation (2D bicycle model).
%
% Requirements:
%   - MATLAB
%   - Fuzzy Logic Toolbox (mamfis, addInput, addMF, addRule, evalfis)
%
% Run:
%   >> parking_fuzzy_demo

close all; clc;

% Vehicle parameters
L = 2.7;                 % wheelbase [m]
deltaMax = 30*pi/180;    % max steering [rad]
vMax = 1.0;              % max speed magnitude [m/s]
vMin = 0.15;             % min speed magnitude while still moving [m/s]

% Simulation parameters
dt = 0.05;               % [s]
maxSteps = 1500;

% Animation control (MATLAB Online often renders too fast otherwise)
realTime = true;         % true = play like a video
speedUp = 1.0;           % 1 = real-time, 2 = twice faster, 0.5 = slower

% Target parking pose (center of the spot)
Tfinal.x = 0;
Tfinal.y = 0;
Tfinal.psi = 0;               % aligned with x axis

% Initial pose (start somewhere “outside”)
% Note: with v < 0 (reverse), starting with x > target.x will move toward the target.
S.x = 7.0;
S.y = 2.0;
S.psi = 20*pi/180;

% Parking spot (simple rectangle) in target frame; purely for visualization
spot.length = 6.0; % [m]
spot.width  = 2.6; % [m]
spot.origin = [-spot.length/2, -spot.width/2]; % bottom-left corner in target frame

% Simple autonomous "planner": first reach an approach pose (near the slot entrance),
% then switch target to the final parking pose.
Tapproach = Tfinal;
Tapproach.x = spot.length/2 + 1.5; % a point in front of the slot
Tapproach.y = 1.3;                % slightly above center (helps create a parking-like arc)
Tapproach.psi = 0;

mode = "approach"; % approach -> park
T = Tapproach;

fis = make_fis_parking(deltaMax);

% Logging
traj = nan(maxSteps, 3);

figure('Color','w');
hold on; axis equal; grid on;
xlabel('x [m]'); ylabel('y [m]');
title('Fuzzy Parking Simulation');

% Fixed view window (helps visibility on MATLAB Online)
pad = 4;
xlim([min([S.x Tfinal.x Tapproach.x]) - pad, max([S.x Tfinal.x Tapproach.x]) + pad]);
ylim([min([S.y Tfinal.y Tapproach.y]) - pad, max([S.y Tfinal.y Tapproach.y]) + pad]);

% Draw parking spot in world frame
spotWorld = localRectToWorld(spot.origin(1), spot.origin(2), spot.length, spot.width, T);
hSpot = patch(spotWorld(:,1), spotWorld(:,2), [0.95 0.95 0.95], 'EdgeColor', [0.4 0.4 0.4]);

% Main loop
state = S;

% Efficient artists (avoid creating thousands of patches)
hTraj = animatedline('Color', 'b', 'LineWidth', 1.2);
addpoints(hTraj, state.x, state.y);
[hCarPatch, hCarLine] = initCarArtist(state, 4.3, 1.9, [0 0.45 0.9]);
hTarget = plot(T.x, T.y, 'kx', 'MarkerSize', 10, 'LineWidth', 2);
legend([hSpot, hTraj, hCarPatch, hTarget], {'Parking spot','Trajectory','Car','Target'}, 'Location','best');

% HUD (time + speed)
ax = gca;
hHud = text(ax, 0.02, 0.98, '', 'Units','normalized', 'HorizontalAlignment','left', ...
    'VerticalAlignment','top', 'Color',[1 1 1], 'FontWeight','bold');

for k = 1:maxSteps
    traj(k,:) = [state.x, state.y, state.psi];

    t = (k-1) * dt;

    addpoints(hTraj, state.x, state.y);
    ensureInView(state.x, state.y, 2.0);

    % Errors computed in current target frame
    [eY, ePsi, eX] = computeErrors(state, T);

    % Simple speed control: drive toward target and slow down near it.
    d = hypot(eX, eY);
    % Autonomous mode switching
    if mode == "approach"
        if d < 0.35 && abs(ePsi) < 10*pi/180
            mode = "park";
            T = Tfinal;
            set(hTarget, 'XData', T.x, 'YData', T.y);
            % recompute errors w.r.t new target
            [eY, ePsi, eX] = computeErrors(state, T);
            d = hypot(eX, eY);
        end
    else
        if d < 0.20 && abs(ePsi) < 5*pi/180
            traj = traj(1:k,:);
            fprintf('Converged in %d steps (t=%.2fs).\n', k, (k-1)*dt);
            break;
        end
    end

    % Direction: if we are in front of the target (eX>0), reverse; otherwise forward.
    dir = -sign(eX);
    if dir == 0
        dir = -1; % default to reverse
    end

    dSlow = 2.0; % [m] distance where we start slowing down
    speedMag = vMin + (vMax - vMin) * min(d / dSlow, 1);
    v = dir * speedMag;

    % Fuzzy control: inputs are [lateral_error, heading_error]
    % Clamp inputs to the FIS range to avoid "no rules fired" when errors are large.
    [eYMinMax, ePsiMinMax] = getFisInputRanges(fis);
    eYc = min(max(eY,   eYMinMax(1)),   eYMinMax(2));
    ePsic = min(max(ePsi, ePsiMinMax(1)), ePsiMinMax(2));

    % evalfis signature differs across MATLAB releases.
    try
        delta = evalfis(fis, [eYc, ePsic]);
    catch
        delta = evalfis([eYc, ePsic], fis);
    end
    delta = min(max(delta, -deltaMax), deltaMax);

    % Robust sign choice: try delta and -delta, keep the one that reduces error.
    if abs(delta) > 1e-6
        Jp = oneStepCost(state, v,  delta, L, dt, T);
        Jm = oneStepCost(state, v, -delta, L, dt, T);
        if Jm < Jp
            delta = -delta;
        end
    end

    % Step vehicle model
    state = bicycleStep(state, v, delta, L, dt);

    % Visualization (efficient)
    if mod(k, 2) == 0
        updateCarArtist(hCarPatch, hCarLine, state, 4.3, 1.9);
        set(hHud, 'String', sprintf(['mode = %s\n' ...
            't = %.2f s\n' ...
            'v = %.2f m/s\n' ...
            'delta = %.1f deg\n' ...
            'eX = %.2f m, eY = %.2f m\n' ...
            'ePsi = %.1f deg'], mode, t, v, delta*180/pi, eX, eY, ePsi*180/pi));
        drawnow limitrate;

        if realTime
            pause(max(dt / speedUp, 0));
        end
    end
end

if k == maxSteps
    traj = traj(~isnan(traj(:,1)),:);
    fprintf('Max steps reached; did not converge.\n');
end

% Final update
updateCarArtist(hCarPatch, hCarLine, state, 4.3, 1.9);

% Refit axes to show the whole trajectory
valid = ~isnan(traj(:,1));
traj2 = traj(valid, :);
if ~isempty(traj2)
    refitToTrajectory(traj2(:,1), traj2(:,2), spotWorld(:,1), spotWorld(:,2), Tfinal.x, Tfinal.y);
end

end

function [eY, ePsi, eX] = computeErrors(state, target)
% Transform vehicle position into target frame
c = cos(target.psi); s = sin(target.psi);
dx = state.x - target.x;
dy = state.y - target.y;
% rotate by -target.psi
xRel =  c*dx + s*dy;
yRel = -s*dx + c*dy;

eX = xRel;
eY = yRel;
ePsi = wrapToPiLocal(state.psi - target.psi);
end

function a = wrapToPiLocal(a)
% Robust wrap without Mapping Toolbox
a = atan2(sin(a), cos(a));
end

function corners = localRectToWorld(x0, y0, len, wid, pose)
% Rectangle corners defined in pose frame then rotated+translated to world
pts = [x0,     y0;
       x0+len, y0;
       x0+len, y0+wid;
       x0,     y0+wid];

c = cos(pose.psi); s = sin(pose.psi);
R = [c -s; s c];
corners = (R * pts')' + [pose.x pose.y];
end

function [eYRange, ePsiRange] = getFisInputRanges(fis)
% Returns input ranges for eY and ePsi for both new (mamfis) and legacy FIS.

eYRange = [-3 3];
ePsiRange = [-pi/4 pi/4];

try
    % New API: fis.Inputs(i).Range
    if isprop(fis, 'Inputs') && numel(fis.Inputs) >= 2
        eYRange = fis.Inputs(1).Range;
        ePsiRange = fis.Inputs(2).Range;
        return;
    end
catch
end

% Legacy struct: fis.input(i).range
try
    if isfield(fis, 'input') && numel(fis.input) >= 2
        eYRange = fis.input(1).range;
        ePsiRange = fis.input(2).range;
    end
catch
end
end

function [hPatch, hLine] = initCarArtist(state, carLength, carWidth, color)
[ptsW, noseW] = carGeometryWorld(state, carLength, carWidth);
% Make the car clearly visible on dark themes
hPatch = patch(ptsW(:,1), ptsW(:,2), color, 'EdgeColor', color, 'FaceAlpha', 0.25, 'LineWidth', 2);
hLine = plot([state.x noseW(1)], [state.y noseW(2)], '-', 'Color', color, 'LineWidth', 2);
end

function updateCarArtist(hPatch, hLine, state, carLength, carWidth)
[ptsW, noseW] = carGeometryWorld(state, carLength, carWidth);
set(hPatch, 'XData', ptsW(:,1), 'YData', ptsW(:,2));
set(hLine, 'XData', [state.x noseW(1)], 'YData', [state.y noseW(2)]);
end

function [ptsW, noseW] = carGeometryWorld(state, carLength, carWidth)
x = state.x; y = state.y; psi = state.psi;
Lcar = carLength;
Wcar = carWidth;
pts = [ -Lcar/2, -Wcar/2;
         Lcar/2, -Wcar/2;
         Lcar/2,  Wcar/2;
        -Lcar/2,  Wcar/2 ];

c = cos(psi); s = sin(psi);
R = [c -s; s c];
ptsW = (R * pts')' + [x y];

noseLocal = [Lcar/2, 0];
noseW = (R * noseLocal')' + [x y];
end

function J = oneStepCost(state, v, delta, L, dt, target)
% Cost after one simulation step: lower is better.
nextState = bicycleStep(state, v, delta, L, dt);
[eY, ePsi, eX] = computeErrors(nextState, target);

% Weights tuned for stability (position dominates orientation near target)
wX = 1.0;
wY = 2.0;
wPsi = 0.5;

J = wX*(eX^2) + wY*(eY^2) + wPsi*(ePsi^2);
end

function ensureInView(x, y, margin)
% Expand current axes limits if point (x,y) is outside.
ax = gca;
xl = xlim(ax);
yl = ylim(ax);

changed = false;
if x < xl(1) + margin
    xl(1) = x - margin; changed = true;
end
if x > xl(2) - margin
    xl(2) = x + margin; changed = true;
end
if y < yl(1) + margin
    yl(1) = y - margin; changed = true;
end
if y > yl(2) - margin
    yl(2) = y + margin; changed = true;
end

if changed
    xlim(ax, xl);
    ylim(ax, yl);
end
end

function refitToTrajectory(tx, ty, sx, sy, targetX, targetY)
% Fit axes to include trajectory + spot + target.
pad = 1.5;
xmin = min([tx(:); sx(:); targetX]);
xmax = max([tx(:); sx(:); targetX]);
ymin = min([ty(:); sy(:); targetY]);
ymax = max([ty(:); sy(:); targetY]);

ax = gca;
xlim(ax, [xmin - pad, xmax + pad]);
ylim(ax, [ymin - pad, ymax + pad]);
end
