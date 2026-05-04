function parallel_parking_fuzzy_autonomous()
%PARALLEL_PARKING_FUZZY_AUTONOMOUS Parallel parking with 4 sensors + front/rear cameras.
%
% - Top view (world)
% - 4 corner "ultrasonic" sensors (ray casting)
% - Front camera view (2D FOV)
% - Rear camera view (2D FOV)
% - Fuzzy controller outputs steering + speed magnitude

close all; clc;

%% Vehicle
car.L = 2.7;              % wheelbase [m]
car.length = 4.3;         % bumper-to-bumper [m]
car.width  = 1.8;         % [m]
car.deltaMax = 30*pi/180; % [rad]

%% Scenario (simple axis-aligned world)
curbY = 0; % curb line at y=0

spot.length = 6.0;
spot.width = 2.6;
spot.xMin = -spot.length/2;
spot.xMax =  spot.length/2;
spot.yMin = curbY;
spot.yMax = curbY + spot.width;

parked.length = 4.5;
parked.width  = 1.9;

frontCar = axisAlignedRect(spot.xMax + 0.6, curbY, parked.length, parked.width);
rearCar  = axisAlignedRect(spot.xMin - 0.6 - parked.length, curbY, parked.length, parked.width);
curbWall = axisAlignedRect(-50, curbY - 0.05, 100, 0.05);

obstacles = {frontCar, rearCar, curbWall};

%% Targets
Tfinal.x = 0;
Tfinal.y = curbY + parked.width/2;
Tfinal.psi = 0;

Tapproach = Tfinal;
Tapproach.x = spot.xMax + 2.0;
Tapproach.y = curbY + 3.2;
Tapproach.psi = 0;

%% Initial state (approach from left -> right)
state.x = spot.xMin - 8.0;
state.y = curbY + 3.2;
state.psi = 0;

%% Sensors
sensor.maxRange = 4.0;
sensor.mounts = makeCornerSensorMounts(car);

%% Control
fis = make_fis_parallel_parking(car.deltaMax);

vMax = 1.0;
vMin = 0.10;
dt = 0.05;
maxSteps = 2500;

realTime = true;
speedUp = 1.0;

%% Visualization
fig = figure('Color','w');
% Make the top view larger (easier to verify autonomous parking)
tiledlayout(fig, 2, 2, 'Padding','compact', 'TileSpacing','compact');

axWorld = nexttile([2 1]); hold(axWorld,'on'); axis(axWorld,'equal'); grid(axWorld,'on');
xlabel(axWorld,'x [m]'); ylabel(axWorld,'y [m]'); title(axWorld,'Top view (world)');

spotPoly = rectToPoly([spot.xMin, spot.yMin, spot.length, spot.width]);
patch(axWorld, spotPoly(:,1), spotPoly(:,2), [0.97 0.97 0.97], 'EdgeColor',[0.4 0.4 0.4]);

for i = 1:numel(obstacles)
    r = obstacles{i};
    p = rectToPoly([r.x, r.y, r.w, r.h]);
    patch(axWorld, p(:,1), p(:,2), [0.85 0.85 0.85], 'EdgeColor',[0.3 0.3 0.3]);
end

hTraj = animatedline(axWorld, 'Color','b', 'LineWidth', 1.2);
addpoints(hTraj, state.x, state.y);
[hCarPatch, hCarLine] = initCarArtistAx(axWorld, state, car.length, car.width, [0 0.45 0.9]);
plot(axWorld, Tfinal.x, Tfinal.y, 'kx', 'LineWidth', 2, 'MarkerSize', 10);

hRays = gobjects(4,1);
for i = 1:4
    hRays(i) = plot(axWorld, [state.x state.x], [state.y state.y], '-', 'Color',[1 0.6 0], 'LineWidth', 1);
end

xlim(axWorld, [rearCar.x - 6, frontCar.x + frontCar.w + 8]);
ylim(axWorld, [curbY - 1, curbY + 6]);

hHud = text(axWorld, 0.02, 0.98, '', 'Units','normalized', 'HorizontalAlignment','left', ...
    'VerticalAlignment','top', 'Color',[0 0 0], 'FontWeight','bold', 'BackgroundColor',[1 1 1]);

cam.fov = 60*pi/180;
cam.range = 15.0;

axCamF = nexttile; hold(axCamF,'on'); axis(axCamF,'equal'); grid(axCamF,'on');
xlabel(axCamF,'x_{cam} [m]'); ylabel(axCamF,'y_{cam} [m]'); title(axCamF,'Front camera (2D)');
hCamFovF = plot(axCamF, nan, nan, 'w-');
hCamObsF = gobjects(numel(obstacles),1);
for i = 1:numel(obstacles)
    hCamObsF(i) = patch(axCamF, nan, nan, [0.85 0.85 0.85], 'EdgeColor',[0.3 0.3 0.3]);
end
setupCameraAxes(axCamF, cam, "front");

axCamR = nexttile; hold(axCamR,'on'); axis(axCamR,'equal'); grid(axCamR,'on');
xlabel(axCamR,'x_{cam} [m]'); ylabel(axCamR,'y_{cam} [m]'); title(axCamR,'Rear camera (2D)');
hCamFovR = plot(axCamR, nan, nan, 'w-');
hCamObsR = gobjects(numel(obstacles),1);
for i = 1:numel(obstacles)
    hCamObsR(i) = patch(axCamR, nan, nan, [0.85 0.85 0.85], 'EdgeColor',[0.3 0.3 0.3]);
end
setupCameraAxes(axCamR, cam, "rear");

mode = "approach";
T = Tapproach;
prevMode = mode;

for k = 1:maxSteps
    t = (k-1)*dt;

    [d, rayEnds] = simulateUltrasonicCorners(state, car, sensor, obstacles);

    [eY, ePsi, eX] = computeErrors(state, T);
    distToT = hypot(eX, eY);

    if mode == "approach"
        if distToT < 0.8 && abs(ePsi) < 10*pi/180
            mode = "reverse_in";
            T = Tfinal;
        end
    elseif mode == "reverse_in"
        if d.RR < 0.8 || state.psi < -35*pi/180
            mode = "counter_steer";
        end
    elseif mode == "counter_steer"
        if abs(state.psi) < 6*pi/180 && d.RR > 0.25 && d.RL > 0.25
            mode = "finish";
        end
    end

    if mode == "finish"
        fprintf('Finished at t=%.2fs\n', t);
        break;
    end

    if mode ~= prevMode
        fprintf('Mode change: %s -> %s at t=%.2fs\n', prevMode, mode, t);
        prevMode = mode;
    end

    if mode == "reverse_in"
        psiDes = -45*pi/180;
        dirSign = -1;
    elseif mode == "counter_steer"
        psiDes = 0;
        dirSign = -1;
    else
        psiDes = 0;
        dirSign = +1;
    end

    psiErr = atan2(sin(psiDes - state.psi), cos(psiDes - state.psi));

    % Avoid boundary case at exactly maxRange
    epsD = 1e-6;
    drr = min(max(d.RR, 0), sensor.maxRange - epsD);
    dfr = min(max(d.FR, 0), sensor.maxRange - epsD);

    try
        out = evalfis(fis, [psiErr, drr, dfr]);
    catch
        out = evalfis([psiErr, drr, dfr], fis);
    end

    deltaCmd = out(1);
    speedMag = out(2);

    % Safety: slow down if very close
    closeStop = min([d.RR d.RL d.FR d.FL]);
    if closeStop < 0.25
        speedMag = 0;
    end

    deltaCmd = min(max(deltaCmd, -car.deltaMax), car.deltaMax);

    speedMag = min(max(speedMag, 0), vMax);
    speedMag = max(speedMag, vMin) * (speedMag > 0);

    v = dirSign * speedMag;

    % Integrate
    state = bicycleStep(state, v, deltaCmd, car.L, dt);

    % Log + draw
    addpoints(hTraj, state.x, state.y);
    updateCarArtistAx(hCarPatch, hCarLine, state, car.length, car.width);

    for i = 1:4
        set(hRays(i), 'XData', [rayEnds(i,1) rayEnds(i,3)], 'YData', [rayEnds(i,2) rayEnds(i,4)]);
    end

    updateCameraView(hCamFovF, hCamObsF, state, obstacles, cam, "front");
    updateCameraView(hCamFovR, hCamObsR, state, obstacles, cam, "rear");

    set(hHud, 'String', sprintf(['mode=%s\n' ...
        't=%.2fs\n' ...
        'x=%.2f y=%.2f psi=%.1f deg\n' ...
        'v=%.2f m/s, delta=%.1f deg\n' ...
        'dFL=%.2f dFR=%.2f\n' ...
        'dRL=%.2f dRR=%.2f'], ...
        mode, t, state.x, state.y, state.psi*180/pi, v, deltaCmd*180/pi, d.FL, d.FR, d.RL, d.RR));

    drawnow limitrate;
    if realTime
        pause(max(dt/speedUp, 0));
    end

    % Collision check
    if checkCollision(state, car, obstacles)
        warning('Collision detected; stopping.');
        break;
    end
end

end

%% ---------- Helpers (local functions) ----------

function r = axisAlignedRect(x, y, w, h)
r.x = x; r.y = y; r.w = w; r.h = h;
end

function poly = rectToPoly(rect)
% rect = [x y w h], returns 4x2 corners
x = rect(1); y = rect(2); w = rect(3); h = rect(4);
poly = [x y; x+w y; x+w y+h; x y+h];
end

function [eY, ePsi, eX] = computeErrors(state, target)
% Errors in target frame
c = cos(target.psi); s = sin(target.psi);
dx = state.x - target.x;
dy = state.y - target.y;
xRel =  c*dx + s*dy;
yRel = -s*dx + c*dy;

eX = xRel;
eY = yRel;
ePsi = atan2(sin(state.psi - target.psi), cos(state.psi - target.psi));
end

function mounts = makeCornerSensorMounts(car)
% Corners in vehicle frame (centered)
L = car.length; W = car.width;
mounts(1).name = 'FL'; mounts(1).p = [ L/2,  W/2]; mounts(1).ang =  15*pi/180; % slightly outward
mounts(2).name = 'FR'; mounts(2).p = [ L/2, -W/2]; mounts(2).ang = -15*pi/180;
mounts(3).name = 'RL'; mounts(3).p = [-L/2,  W/2]; mounts(3).ang =  pi - 15*pi/180;
mounts(4).name = 'RR'; mounts(4).p = [-L/2, -W/2]; mounts(4).ang =  pi + 15*pi/180;
end

function [d, rayEnds] = simulateUltrasonicCorners(state, car, sensor, obstacles)
% Returns distances for FL/FR/RL/RR and ray endpoints [x0 y0 x1 y1] per sensor.

c = cos(state.psi); s = sin(state.psi);
R = [c -s; s c];

d = struct('FL',sensor.maxRange,'FR',sensor.maxRange,'RL',sensor.maxRange,'RR',sensor.maxRange);
rayEnds = zeros(4,4);

for i = 1:4
    m = sensor.mounts(i);
    pW = (R * m.p(:))' + [state.x state.y];
    dirAng = state.psi + m.ang;
    dir = [cos(dirAng) sin(dirAng)];

    dist = sensor.maxRange;
    for j = 1:numel(obstacles)
        r = obstacles{j};
        dist = min(dist, rayRectDistance(pW, dir, r));
    end

    name = m.name;
    d.(name) = dist;

    pEnd = pW + dir * dist;
    rayEnds(i,:) = [pW(1) pW(2) pEnd(1) pEnd(2)];
end
end

function dist = rayRectDistance(p0, dir, r)
% Distance from ray (p0 + t*dir, t>=0) to first intersection with axis-aligned rect.
% Returns +Inf if no hit.

% Rectangle edges as segments
x0 = r.x; y0 = r.y; x1 = r.x + r.w; y1 = r.y + r.h;
segs = [x0 y0 x1 y0;
        x1 y0 x1 y1;
        x1 y1 x0 y1;
        x0 y1 x0 y0];

best = inf;
for k = 1:4
    a = segs(k,1:2); b = segs(k,3:4);
    t = raySegmentIntersect(p0, dir, a, b);
    if ~isnan(t) && t >= 0
        best = min(best, t);
    end
end

dist = best;
end

function t = raySegmentIntersect(p0, dir, a, b)
% Solve p0 + t*dir = a + u*(b-a), with u in [0,1]
% Returns t (ray parameter) or NaN.

v = b - a;
A = [dir(:), -v(:)];
if abs(det(A)) < 1e-9
    t = NaN;
    return;
end
x = A \ (a(:) - p0(:));
tRay = x(1);
u = x(2);
if u >= 0 && u <= 1
    t = tRay;
else
    t = NaN;
end
end

function collided = checkCollision(state, car, obstacles)
% Oriented ego rect vs axis-aligned obstacle rect using polyshape overlap
polyEgo = polyshape(orientedRectCorners(state, car.length, car.width));
collided = false;
for i = 1:numel(obstacles)
    r = obstacles{i};
    polyObs = polyshape(rectToPoly([r.x r.y r.w r.h]));
    inter = intersect(polyEgo, polyObs);
    if inter.NumRegions > 0 && area(inter) > 1e-6
        collided = true;
        return;
    end
end
end

function corners = orientedRectCorners(state, L, W)
% 4 corners in world
pts = [ -L/2 -W/2;
         L/2 -W/2;
         L/2  W/2;
        -L/2  W/2 ];

c = cos(state.psi); s = sin(state.psi);
R = [c -s; s c];
corners = (R * pts')' + [state.x state.y];
end

function [hPatch, hLine] = initCarArtistAx(ax, state, carLength, carWidth, color)
[ptsW, noseW] = carGeometryWorld(state, carLength, carWidth);
hPatch = patch(ax, ptsW(:,1), ptsW(:,2), color, 'EdgeColor', color, 'FaceAlpha', 0.25, 'LineWidth', 2);
hLine = plot(ax, [state.x noseW(1)], [state.y noseW(2)], '-', 'Color', color, 'LineWidth', 2);
end

function updateCarArtistAx(hPatch, hLine, state, carLength, carWidth)
[ptsW, noseW] = carGeometryWorld(state, carLength, carWidth);
set(hPatch, 'XData', ptsW(:,1), 'YData', ptsW(:,2));
set(hLine, 'XData', [state.x noseW(1)], 'YData', [state.y noseW(2)]);
end

function [ptsW, noseW] = carGeometryWorld(state, carLength, carWidth)
pts = [ -carLength/2, -carWidth/2;
         carLength/2, -carWidth/2;
         carLength/2,  carWidth/2;
        -carLength/2,  carWidth/2 ];

c = cos(state.psi); s = sin(state.psi);
R = [c -s; s c];
ptsW = (R * pts')' + [state.x state.y];

noseLocal = [carLength/2, 0];
noseW = (R * noseLocal')' + [state.x state.y];
end

function setupCameraAxes(axCam, cam, which)
yMax = cam.range*tan(cam.fov/2);
if which == "rear"
    xlim(axCam, [-cam.range 0]);
else
    xlim(axCam, [0 cam.range]);
end
ylim(axCam, [-yMax yMax]);
end

function updateCameraView(hFov, hObs, state, obstacles, cam, which)
axCam = ancestor(hFov, 'axes');
f = cam.fov/2;
yMax = cam.range*tan(f);

% FOV polyline (2 rays + range line)
if which == "rear"
    set(hFov, 'XData', [0 -cam.range -cam.range 0 -cam.range], ...
              'YData', [0  yMax      -yMax     0  0]);
else
    set(hFov, 'XData', [0 cam.range cam.range 0 cam.range], ...
              'YData', [0 yMax     -yMax     0 0]);
end
set(hFov, 'Color', [1 1 1], 'LineWidth', 1.5);

c = cos(state.psi); s = sin(state.psi);
R = [c -s; s c];

for i = 1:numel(obstacles)
    r = obstacles{i};
    pW = rectToPoly([r.x r.y r.w r.h]);
    pE = (R' * (pW - [state.x state.y])')';

    % For front camera: x>0 is in front. For rear camera: x<0 is behind.
    pC = pE;
    if which == "rear"
        inFront = pC(:,1) < 0;
        inRange = pC(:,1) > -cam.range;
        inFov = abs(pC(:,2)) < (-pC(:,1))*tan(f) + 1e-6;
    else
        inFront = pC(:,1) > 0;
        inRange = pC(:,1) < cam.range;
        inFov = abs(pC(:,2)) < (pC(:,1))*tan(f) + 1e-6;
    end
    visible = any(inFront & inRange & inFov);

    if visible
        set(hObs(i), 'XData', pC(:,1), 'YData', pC(:,2));
    else
        set(hObs(i), 'XData', nan, 'YData', nan);
    end
end

if which == "rear"
    xlim(axCam, [-cam.range 0]);
else
    xlim(axCam, [0 cam.range]);
end
ylim(axCam, [-yMax yMax]);
end
