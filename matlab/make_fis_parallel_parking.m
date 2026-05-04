function fis = make_fis_parallel_parking(deltaMax)
%MAKE_FIS_PARALLEL_PARKING FIS for parallel parking using sensors.
%
% Inputs:
%   psiErr : desired yaw error [rad] (negative => need turn right)
%   dRR    : rear-right distance [m]
%   dFR    : front-right distance [m]
% Outputs:
%   delta  : steering angle [rad]
%   speed  : speed magnitude [m/s]

psiMax = 60*pi/180;
psiMaxExt = 1.05*psiMax;

% Slightly extend distance range to avoid edge-case membership=0 at d==max.
% (Common when sensors saturate at exactly maxRange.)
dMax = 4.1;

useNewApi = exist('mamfis', 'file') == 2;

if ~useNewApi
    % Legacy API
    fis = newfis('ParallelParkingFIS', 'mamdani');

    fis = addvar(fis, 'input', 'psiErr', [-psiMaxExt psiMaxExt]);
    fis = addmf(fis, 'input', 1, 'NB', 'trapmf', [-psiMaxExt -psiMaxExt -psiMax -psiMax/2]);
    fis = addmf(fis, 'input', 1, 'NS', 'trimf',  [-psiMax -psiMax/2 0]);
    fis = addmf(fis, 'input', 1, 'Z',  'trimf',  [-psiMax/2 0 psiMax/2]);
    fis = addmf(fis, 'input', 1, 'PS', 'trimf',  [0 psiMax/2 psiMax]);
    fis = addmf(fis, 'input', 1, 'PB', 'trapmf', [psiMax/2 psiMax psiMaxExt psiMaxExt]);

    fis = addvar(fis, 'input', 'dRR', [0 dMax]);
    fis = addmf(fis, 'input', 2, 'N', 'trapmf', [0 0 0.4 0.8]);
    fis = addmf(fis, 'input', 2, 'M', 'trimf', [0.6 1.6 2.6]);
    fis = addmf(fis, 'input', 2, 'F', 'trapmf', [2.0 3.0 4.0 dMax]);

    fis = addvar(fis, 'input', 'dFR', [0 dMax]);
    fis = addmf(fis, 'input', 3, 'N', 'trapmf', [0 0 0.4 0.8]);
    fis = addmf(fis, 'input', 3, 'M', 'trimf', [0.6 1.6 2.6]);
    fis = addmf(fis, 'input', 3, 'F', 'trapmf', [2.0 3.0 4.0 dMax]);

    fis = addvar(fis, 'output', 'delta', [-deltaMax deltaMax]);
    fis = addmf(fis, 'output', 1, 'RB', 'trimf', [0.2*deltaMax deltaMax deltaMax]);
    fis = addmf(fis, 'output', 1, 'RS', 'trimf', [0 deltaMax/2 deltaMax]);
    fis = addmf(fis, 'output', 1, 'Z',  'trimf', [-deltaMax/3 0 deltaMax/3]);
    fis = addmf(fis, 'output', 1, 'LS', 'trimf', [-deltaMax -deltaMax/2 0]);
    fis = addmf(fis, 'output', 1, 'LB', 'trimf', [-deltaMax -deltaMax -0.2*deltaMax]);

    fis = addvar(fis, 'output', 'speed', [0 1.0]);
    fis = addmf(fis, 'output', 2, 'S', 'trapmf', [0 0 0.15 0.35]);
    fis = addmf(fis, 'output', 2, 'M', 'trimf', [0.25 0.55 0.85]);
    fis = addmf(fis, 'output', 2, 'F', 'trapmf', [0.7 0.9 1.0 1.0]);

    rules = buildRules();
    fis = addrule(fis, rules);
    return;
end

% New API
fis = mamfis('Name','ParallelParkingFIS');

fis = addInput(fis, [-psiMaxExt psiMaxExt], 'Name','psiErr');
fis = addMF(fis, 'psiErr', 'trapmf', [-psiMaxExt -psiMaxExt -psiMax -psiMax/2], 'Name','NB');
fis = addMF(fis, 'psiErr', 'trimf',  [-psiMax -psiMax/2 0],                    'Name','NS');
fis = addMF(fis, 'psiErr', 'trimf',  [-psiMax/2 0 psiMax/2],                    'Name','Z');
fis = addMF(fis, 'psiErr', 'trimf',  [0 psiMax/2 psiMax],                       'Name','PS');
fis = addMF(fis, 'psiErr', 'trapmf', [psiMax/2 psiMax psiMaxExt psiMaxExt],     'Name','PB');

fis = addInput(fis, [0 dMax], 'Name','dRR');
fis = addMF(fis, 'dRR', 'trapmf', [0 0 0.4 0.8],        'Name','N');
fis = addMF(fis, 'dRR', 'trimf',  [0.6 1.6 2.6],        'Name','M');
fis = addMF(fis, 'dRR', 'trapmf', [2.0 3.0 4.0 dMax],   'Name','F');

fis = addInput(fis, [0 dMax], 'Name','dFR');
fis = addMF(fis, 'dFR', 'trapmf', [0 0 0.4 0.8],        'Name','N');
fis = addMF(fis, 'dFR', 'trimf',  [0.6 1.6 2.6],        'Name','M');
fis = addMF(fis, 'dFR', 'trapmf', [2.0 3.0 4.0 dMax],   'Name','F');

fis = addOutput(fis, [-deltaMax deltaMax], 'Name','delta');
fis = addMF(fis, 'delta', 'trimf', [0.2*deltaMax deltaMax deltaMax],   'Name','RB');
fis = addMF(fis, 'delta', 'trimf', [0 deltaMax/2 deltaMax],            'Name','RS');
fis = addMF(fis, 'delta', 'trimf', [-deltaMax/3 0 deltaMax/3],         'Name','Z');
fis = addMF(fis, 'delta', 'trimf', [-deltaMax -deltaMax/2 0],          'Name','LS');
fis = addMF(fis, 'delta', 'trimf', [-deltaMax -deltaMax -0.2*deltaMax],'Name','LB');

fis = addOutput(fis, [0 1.0], 'Name','speed');
fis = addMF(fis, 'speed', 'trapmf', [0 0 0.15 0.35], 'Name','S');
fis = addMF(fis, 'speed', 'trimf',  [0.25 0.55 0.85], 'Name','M');
fis = addMF(fis, 'speed', 'trapmf', [0.7 0.9 1.0 1.0], 'Name','F');

fis = addRule(fis, buildRules());

end

function rules = buildRules()
% Rule format: [psiErr dRR dFR delta speed weight AND]
% Indexing:
% psiErr: NB=1 NS=2 Z=3 PS=4 PB=5
% dRR: N=1 M=2 F=3
% dFR: N=1 M=2 F=3
% delta: RB=1 RS=2 Z=3 LS=4 LB=5
% speed: S=1 M=2 F=3

% NOTE: Use 0 in antecedents as "don't care" to guarantee coverage.
% Without this, common sensor combinations (e.g. dFR=Medium) may fire no rules.

rules = [
    % --- Generic steering (always defined) ---
    % psiErr NB/NS -> "right" steer; Z -> straight; PS/PB -> "left" steer.
    1 0 0 1 2 1 1;
    2 0 0 2 2 1 1;
    3 0 0 3 2 1 1;
    4 0 0 4 2 1 1;
    5 0 0 5 2 1 1;

    % --- Slow down when front-right is close ---
    1 0 1 1 1 1 1;
    2 0 1 2 1 1 1;
    3 0 1 3 1 1 1;
    4 0 1 4 1 1 1;
    5 0 1 5 1 1 1;

    % --- Slow down when rear-right is close (during reverse) ---
    1 1 0 1 1 1 1;
    2 1 0 2 1 1 1;
    3 1 0 3 1 1 1;
    4 1 0 4 1 1 1;
    5 1 0 5 1 1 1;

    % --- Speed up when both are far and heading is small ---
    3 3 3 3 3 1 1;
];
end
