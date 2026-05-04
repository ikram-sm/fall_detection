function h = drawCar(state, carLength, carWidth, color)
%DRAWCAR Draw a simple rectangle car at pose (x,y,psi).

x = state.x; y = state.y; psi = state.psi;

% Car rectangle in its local frame (centered)
L = carLength;
W = carWidth;
pts = [ -L/2, -W/2;
         L/2, -W/2;
         L/2,  W/2;
        -L/2,  W/2 ];

c = cos(psi); s = sin(psi);
R = [c -s; s c];
ptsW = (R * pts')' + [x y];

h = patch(ptsW(:,1), ptsW(:,2), color, 'EdgeColor', color, 'FaceAlpha', 0.10);

% Heading line
noseLocal = [L/2, 0];
noseW = (R * noseLocal')' + [x y];
plot([x noseW(1)], [y noseW(2)], '-', 'Color', color, 'LineWidth', 1.2);
end
