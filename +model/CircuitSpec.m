classdef CircuitSpec
    % Electrical topology and temperature-dependent reference resistance.
    properties
        topology = "series"
        T_ref_C = 20
        V_rated_V = 13.5
        V_eval_list_V = [12, 13.5, 14.4]
        P20_W = 60
        R20_ohm = NaN
        branchR20_ohm = []
        dutyCycle = 1
        rtMode = "linear"
        alpha_per_C = 0.002
        polyCoeffs = [0.002, 0]
        tableT_C = []
        tableR_ohm = []
    end
    methods
        function obj = CircuitSpec(varargin)
            if mod(numel(varargin), 2) ~= 0
                error('HTRBench:InvalidArgument', 'Circuit properties require name-value pairs.');
            end
            for k = 1:2:numel(varargin)
                key = char(string(varargin{k}));
                if ~isprop(obj, key)
                    error('HTRBench:InvalidArgument', 'Unknown circuit property: %s', key);
                end
                obj.(key) = varargin{k+1};
            end
            obj.validate();
        end
        function referenceOhm = referenceResistance(obj)
            if isnan(obj.R20_ohm)
                referenceOhm = obj.V_rated_V^2 / obj.P20_W;
            else
                referenceOhm = obj.R20_ohm;
            end
        end
        function validate(obj)
            if ~ismember(string(obj.topology), ["series","parallel"])
                error('HTRBench:InvalidCircuit', 'Topology must be series or parallel.');
            end
            if ~ismember(string(obj.rtMode), ["linear","poly","table"])
                error('HTRBench:InvalidCircuit', 'Unknown resistance-temperature mode.');
            end
            validateattributes(obj.V_rated_V, {'numeric'}, {'scalar','real','finite','positive'});
            validateattributes(obj.P20_W, {'numeric'}, {'scalar','real','finite','positive'});
            validateattributes(obj.dutyCycle, {'numeric'}, {'scalar','real','finite','>',0,'<=',1});
            if ~isnan(obj.R20_ohm)
                validateattributes(obj.R20_ohm, {'numeric'}, {'scalar','real','finite','positive'});
            end
            if any(~isfinite(obj.V_eval_list_V)) || any(obj.V_eval_list_V <= 0)
                error('HTRBench:InvalidCircuit', 'Evaluation voltages must be positive.');
            end
            if ~isempty(obj.branchR20_ohm) && ...
                    (any(~isfinite(obj.branchR20_ohm)) || any(obj.branchR20_ohm <= 0))
                error('HTRBench:InvalidCircuit', 'Branch resistances must be positive.');
            end
            if string(obj.rtMode) == "table"
                if numel(obj.tableT_C) < 2 || numel(obj.tableT_C) ~= numel(obj.tableR_ohm) || ...
                        any(diff(obj.tableT_C) <= 0) || any(obj.tableR_ohm <= 0)
                    error('HTRBench:InvalidCircuit', 'Resistance table must have ordered positive samples.');
                end
            end
        end
    end
end
