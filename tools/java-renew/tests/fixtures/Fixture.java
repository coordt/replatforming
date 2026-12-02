public class Fixture {
    public static int add(int left, int right) {
        return left + right;
    }

    public static void main(String[] args) {
        if (add(2, 3) != 5) {
            throw new AssertionError("regression fixture failed");
        }
    }
}
