package demo.weather;

/** Valeur immuable : une température en degrés Celsius. */
public final class Temperature {
    private final double celsius;

    public Temperature(double celsius) {
        this.celsius = celsius;
    }

    public double getCelsius() {
        return celsius;
    }

    public double toFahrenheit() {
        return celsius * 9.0 / 5.0 + 32.0;
    }

    public boolean isFreezing() {
        return celsius <= 0.0;
    }

    @Override
    public String toString() {
        return celsius + " °C";
    }
}
