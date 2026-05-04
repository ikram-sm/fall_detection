function state = bicycleStep(state, v, delta, L, dt)
%BICYCLESTEP One integration step for the kinematic bicycle model.
%
% state: struct with fields x,y,psi

x = state.x;
y = state.y;
psi = state.psi;

x = x + dt * v * cos(psi);
y = y + dt * v * sin(psi);
psi = psi + dt * (v / L) * tan(delta);

state.x = x;
state.y = y;
state.psi = atan2(sin(psi), cos(psi));
end
