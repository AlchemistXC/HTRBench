classdef ThermalData
    % Logger samples and calibrated transfer parameters.
    properties
        t_s = []
        V_V = []
        I_A = []
        T_wire_C = []
        T_cu_C = []
        T_amb_C = 20
        sigma_mm = 8
        eta_transfer = 0.65
        diffusionMode = "masked"
        C_th_J_K = NaN
        R_th_K_W = NaN
        m_cu_kg = NaN
        cp_cu_J_kgK = 385
        R_loss_K_W = NaN
    end
    methods
        function obj = ThermalData(varargin)
            if mod(numel(varargin), 2) ~= 0
                error('HTRBench:InvalidArgument', 'Thermal properties require name-value pairs.');
            end
            for k = 1:2:numel(varargin)
                key = char(string(varargin{k}));
                if ~isprop(obj, key)
                    error('HTRBench:InvalidArgument', 'Unknown thermal property: %s', key);
                end
                obj.(key) = varargin{k+1};
            end
            obj.validate();
        end
        function validate(obj)
            validateattributes(obj.sigma_mm, {'numeric'}, {'scalar','real','finite','positive'});
            validateattributes(obj.eta_transfer, {'numeric'}, {'scalar','real','finite','>=',0,'<=',1});
            if ~ismember(string(obj.diffusionMode),["masked","legacy"])
                error('HTRBench:InvalidThermalData', ...
                    'Diffusion mode must be masked or legacy.');
            end
            validateattributes(obj.cp_cu_J_kgK, {'numeric'}, ...
                {'scalar','real','finite','positive'});
            optionalPositive = {'C_th_J_K','R_th_K_W', ...
                'm_cu_kg','R_loss_K_W'};
            for k = 1:numel(optionalPositive)
                value = obj.(optionalPositive{k});
                if ~(isnumeric(value) && isscalar(value) && isreal(value) && ...
                        (isnan(value) || (isfinite(value) && value > 0)))
                    error('HTRBench:InvalidThermalData', ...
                        '%s must be positive or NaN when unknown.', ...
                        optionalPositive{k});
                end
            end
            if any(~isfinite(obj.T_amb_C(:))) || ...
                    (~isscalar(obj.T_amb_C) && numel(obj.T_amb_C) ~= numel(obj.t_s))
                error('HTRBench:InvalidThermalData', ...
                    'Ambient temperature must be scalar or match logger time.');
            end
            if ~isempty(obj.t_s)
                validateattributes(obj.t_s, {'numeric'}, {'vector','real','finite'});
                if numel(obj.t_s) < 2
                    error('HTRBench:InvalidLogger', ...
                        'Logger time needs at least two samples.');
                end
                if any(diff(obj.t_s(:)) <= 0)
                    error('HTRBench:InvalidLogger', 'Logger time must strictly increase.');
                end
            end
            fields = {'V_V','I_A','T_wire_C','T_cu_C'};
            for k = 1:numel(fields)
                values = obj.(fields{k});
                if ~isempty(values) && (numel(values) ~= numel(obj.t_s) || any(~isfinite(values(:))))
                    error('HTRBench:InvalidLogger', '%s must match the time vector.', fields{k});
                end
            end
        end
    end
end
