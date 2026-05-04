function fis = make_fis_parking(deltaMax)
%MAKE_FIS_PARKING Builds a simple Mamdani FIS for parking.
%
% Inputs:
%   eY   : lateral error in target frame [m]
%   ePsi : heading error [rad]
% Output:
%   delta: steering angle [rad]

% Typical error ranges (tune if needed)
eYMax = 3.0;          % [m]
ePsiMax = 45*pi/180;  % [rad]

useNewApi = exist('mamfis', 'file') == 2;

if ~useNewApi
    % Legacy Fuzzy Logic Toolbox API (newfis/addvar/addmf/addrule)
    fis = newfis('ParkingFIS', 'mamdani');

    fis = addvar(fis, 'input',  'eY',   [-eYMax, eYMax]);
    fis = addmf(fis, 'input', 1, 'NB', 'trimf', [-eYMax, -eYMax, -eYMax/2]);
    fis = addmf(fis, 'input', 1, 'NS', 'trimf', [-eYMax, -eYMax/2, 0]);
    fis = addmf(fis, 'input', 1, 'Z',  'trimf', [-eYMax/2, 0, eYMax/2]);
    fis = addmf(fis, 'input', 1, 'PS', 'trimf', [0, eYMax/2, eYMax]);
    fis = addmf(fis, 'input', 1, 'PB', 'trimf', [eYMax/2, eYMax, eYMax]);

    fis = addvar(fis, 'input',  'ePsi', [-ePsiMax, ePsiMax]);
    fis = addmf(fis, 'input', 2, 'NB', 'trimf', [-ePsiMax, -ePsiMax, -ePsiMax/2]);
    fis = addmf(fis, 'input', 2, 'NS', 'trimf', [-ePsiMax, -ePsiMax/2, 0]);
    fis = addmf(fis, 'input', 2, 'Z',  'trimf', [-ePsiMax/2, 0, ePsiMax/2]);
    fis = addmf(fis, 'input', 2, 'PS', 'trimf', [0, ePsiMax/2, ePsiMax]);
    fis = addmf(fis, 'input', 2, 'PB', 'trimf', [ePsiMax/2, ePsiMax, ePsiMax]);

    fis = addvar(fis, 'output', 'delta', [-deltaMax, deltaMax]);
    fis = addmf(fis, 'output', 1, 'LB', 'trimf', [-deltaMax, -deltaMax, -deltaMax/2]);
    fis = addmf(fis, 'output', 1, 'LS', 'trimf', [-deltaMax, -deltaMax/2, 0]);
    fis = addmf(fis, 'output', 1, 'Z',  'trimf', [-deltaMax/2, 0, deltaMax/2]);
    fis = addmf(fis, 'output', 1, 'RS', 'trimf', [0, deltaMax/2, deltaMax]);
    fis = addmf(fis, 'output', 1, 'RB', 'trimf', [deltaMax/2, deltaMax, deltaMax]);

    rules = [
        1 1 1 1 1;
        1 2 1 1 1;
        1 3 2 1 1;
        1 4 3 1 1;
        1 5 3 1 1;

        2 1 1 1 1;
        2 2 2 1 1;
        2 3 2 1 1;
        2 4 3 1 1;
        2 5 4 1 1;

        3 1 2 1 1;
        3 2 2 1 1;
        3 3 3 1 1;
        3 4 4 1 1;
        3 5 4 1 1;

        4 1 2 1 1;
        4 2 3 1 1;
        4 3 4 1 1;
        4 4 4 1 1;
        4 5 5 1 1;

        5 1 3 1 1;
        5 2 3 1 1;
        5 3 4 1 1;
        5 4 5 1 1;
        5 5 5 1 1;
    ];

    fis = addrule(fis, rules);
    return;
end

fis = mamfis('Name','ParkingFIS');

% --- Input 1: lateral error eY
fis = addInput(fis, [-eYMax, eYMax], 'Name', 'eY');

fis = addMF(fis, 'eY', 'trimf', [-eYMax, -eYMax, -eYMax/2], 'Name', 'NB');
fis = addMF(fis, 'eY', 'trimf', [-eYMax, -eYMax/2, 0],      'Name', 'NS');
fis = addMF(fis, 'eY', 'trimf', [-eYMax/2, 0, eYMax/2],     'Name', 'Z');
fis = addMF(fis, 'eY', 'trimf', [0, eYMax/2, eYMax],        'Name', 'PS');
fis = addMF(fis, 'eY', 'trimf', [eYMax/2, eYMax, eYMax],    'Name', 'PB');

% --- Input 2: heading error ePsi
fis = addInput(fis, [-ePsiMax, ePsiMax], 'Name', 'ePsi');

fis = addMF(fis, 'ePsi', 'trimf', [-ePsiMax, -ePsiMax, -ePsiMax/2], 'Name', 'NB');
fis = addMF(fis, 'ePsi', 'trimf', [-ePsiMax, -ePsiMax/2, 0],        'Name', 'NS');
fis = addMF(fis, 'ePsi', 'trimf', [-ePsiMax/2, 0, ePsiMax/2],       'Name', 'Z');
fis = addMF(fis, 'ePsi', 'trimf', [0, ePsiMax/2, ePsiMax],          'Name', 'PS');
fis = addMF(fis, 'ePsi', 'trimf', [ePsiMax/2, ePsiMax, ePsiMax],    'Name', 'PB');

% --- Output: steering delta
fis = addOutput(fis, [-deltaMax, deltaMax], 'Name', 'delta');

fis = addMF(fis, 'delta', 'trimf', [-deltaMax, -deltaMax, -deltaMax/2], 'Name', 'LB'); % left big
fis = addMF(fis, 'delta', 'trimf', [-deltaMax, -deltaMax/2, 0],         'Name', 'LS'); % left small
fis = addMF(fis, 'delta', 'trimf', [-deltaMax/2, 0, deltaMax/2],        'Name', 'Z');  % straight
fis = addMF(fis, 'delta', 'trimf', [0, deltaMax/2, deltaMax],           'Name', 'RS'); % right small
fis = addMF(fis, 'delta', 'trimf', [deltaMax/2, deltaMax, deltaMax],    'Name', 'RB'); % right big

% Rule base (simple and robust). Convention:
%   eY > 0 => vehicle is above/left depending on axes, here: +y in target frame.
% We steer to reduce lateral error and heading error.
% Format: [eY ePsi delta weight AND]

rules = [
    % eY NB
    1 1 1 1 1;
    1 2 1 1 1;
    1 3 2 1 1;
    1 4 3 1 1;
    1 5 3 1 1;

    % eY NS
    2 1 1 1 1;
    2 2 2 1 1;
    2 3 2 1 1;
    2 4 3 1 1;
    2 5 4 1 1;

    % eY Z
    3 1 2 1 1;
    3 2 2 1 1;
    3 3 3 1 1;
    3 4 4 1 1;
    3 5 4 1 1;

    % eY PS
    4 1 2 1 1;
    4 2 3 1 1;
    4 3 4 1 1;
    4 4 4 1 1;
    4 5 5 1 1;

    % eY PB
    5 1 3 1 1;
    5 2 3 1 1;
    5 3 4 1 1;
    5 4 5 1 1;
    5 5 5 1 1;
];

fis = addRule(fis, rules);

% Aggregation defaults are fine; but you can uncomment if you want explicit:
% fis.AndMethod = 'min';
% fis.OrMethod = 'max';
% fis.ImplicationMethod = 'min';
% fis.AggregationMethod = 'max';
% fis.DefuzzificationMethod = 'centroid';

end
